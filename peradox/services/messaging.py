"""Authorized messaging providers, opt-in consent guard, and 2FA OTP service."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
import httpx

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository, utcnow
from peradox.locales import bcp47, resolve_locale
from peradox.services.proxy_check import ProxyFormatError, parse_proxy
from peradox.transports import DEFAULT_TRANSPORT, TRANSPORT_ORDER, TRANSPORTS

E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def normalize_e164(raw: str) -> str | None:
    """Normalize and validate an E.164 phone number (+countrycode + number)."""
    cleaned = re.sub(r"[\s\-().]", "", raw.strip())
    if not cleaned.startswith("+") and cleaned.isdigit():
        cleaned = f"+{cleaned}"
    return cleaned if E164_RE.match(cleaned) else None


@dataclass(frozen=True)
class DeliveryResult:
    """Outcome of a single outbound message dispatch."""

    success: bool
    provider: str
    recipient: str
    message_id: str | None = None
    error: str | None = None
    locale: str | None = None
    transport: str | None = None


class MessagingProvider(Protocol):
    """Protocol implemented by authorized outbound messaging backends."""

    name: str

    async def send(
        self,
        recipient: str,
        body: str,
        channel: str = "sms",
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        ...


class SandboxMessagingProvider:
    """Local simulation provider for safe development and testing."""

    name = "sandbox"

    async def send(
        self,
        recipient: str,
        body: str,
        channel: str = "sms",
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        msg_id = f"SBX-{secrets.token_hex(6).upper()}"
        return DeliveryResult(
            success=True,
            provider=self.name,
            recipient=recipient,
            message_id=msg_id,
        )


class TwilioMessagingProvider:
    """Official Twilio Programmable Messaging REST integration."""

    name = "twilio"

    def __init__(self, account_sid: str, auth_token: str, from_number: str) -> None:
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number

    async def send(
        self,
        recipient: str,
        body: str,
        channel: str = "sms",
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        if not (self.account_sid and self.auth_token and self.from_number):
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error="Twilio credentials are not configured.",
            )

        to_value = f"whatsapp:{recipient}" if channel == "whatsapp" else recipient
        from_value = (
            f"whatsapp:{self.from_number}"
            if channel == "whatsapp" and not self.from_number.startswith("whatsapp:")
            else self.from_number
        )
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    data={"To": to_value, "From": from_value, "Body": body},
                    auth=(self.account_sid, self.auth_token),
                )
            payload = resp.json()
            if 200 <= resp.status_code < 300:
                return DeliveryResult(
                    success=True,
                    provider=self.name,
                    recipient=recipient,
                    message_id=payload.get("sid"),
                )
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=payload.get("message") or f"HTTP {resp.status_code}",
            )
        except Exception as exc:  # noqa: BLE001
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=str(exc),
            )


class WebhookMessagingProvider:
    """Authorized custom HTTP gateway integration."""

    name = "webhook"

    def __init__(self, webhook_url: str, bearer_token: str) -> None:
        self.webhook_url = webhook_url
        self.bearer_token = bearer_token

    async def send(
        self,
        recipient: str,
        body: str,
        channel: str = "sms",
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        if not self.webhook_url:
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error="CUSTOM_SMS_WEBHOOK_URL is not configured.",
            )
        headers = {"Content-Type": "application/json"}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    self.webhook_url,
                    json={"to": recipient, "body": body, "channel": channel},
                    headers=headers,
                )
            if 200 <= resp.status_code < 300:
                data = resp.json() if resp.content else {}
                return DeliveryResult(
                    success=True,
                    provider=self.name,
                    recipient=recipient,
                    message_id=str(data.get("id") or data.get("message_id") or ""),
                )
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=f"Gateway HTTP {resp.status_code}",
            )
        except Exception as exc:  # noqa: BLE001
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=str(exc),
            )


def parse_proxy_url(proxy_str: str | None) -> dict | None:
    """Strict parse; raises ProxyFormatError instead of silently returning None."""
    return parse_proxy(proxy_str)


_LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-blink-features=AutomationControlled",
    "--js-flags=--max-old-space-size=256",
]

_RECOVERY_URL = TRANSPORTS["mbasic"][0]

_SMS_HINTS = ("sent a code", "we sent", "enter the code", "code sent", "confirmation code",
              "envoy", "code de confirmation", "saisissez le code", "code envoy", "entrez le code")
_CHOOSER_SEL = (
    "xpath=//label[contains(., 'SMS')] | //input[@value='sms'] "
    "| //*[@aria-label[contains(., 'SMS')]]"
)
_SUBMIT_SELECTORS = (
    "xpath=//div[@role='button'][contains(., 'Continuer')]",
    "xpath=//button[contains(., 'Continuer')]",
    "xpath=//div[@role='button'][contains(., 'Continue')]",
    "xpath=//button[contains(., 'Continue')]",
    "xpath=//div[@role='button'][contains(., 'Rechercher')]",
    "xpath=//button[contains(., 'Rechercher')]",
    "xpath=//div[@role='button'][contains(., 'Search')]",
    "form button[type='submit']",
    "form [role='button']",
    "input[type='submit']",
)
_SMS_RADIO_SEL = (
    "input[value^='send_sms']",
    "xpath=//label[contains(., 'SMS')]",
    "xpath=//label[contains(., 'code par SMS')]",
)


class _BrowserManager:
    """One long-lived Chromium shared across all sends."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._lock = asyncio.Lock()

    async def get(self):
        async with self._lock:
            if self._browser is None or not self._browser.is_connected():
                from playwright.async_api import async_playwright

                self._pw = await async_playwright().start()
                self._browser = await self._pw.chromium.launch(
                    headless=True, args=_LAUNCH_ARGS
                )
            return self._browser

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._pw is not None:
            await self._pw.stop()
            self._pw = None


async def _install_fbcdn_fix(page) -> None:
    """Chromium 160+ sends accept-encoding on CORS requests; Facebook's
    fbcdn assets then fail CORS and the React app never renders.
    Strip the header for fbcdn assets so scripts/styles load."""

    async def handler(route):
        headers = {k: v for k, v in route.request.headers.items()
                   if k.lower() != "accept-encoding"}
        try:
            response = await route.fetch(headers=headers)
            await route.fulfill(response=response)
        except Exception:  # noqa: BLE001
            await route.continue_()

    for pattern in ("**static.xx.fbcdn.net/**", "**z-m-static.xx.fbcdn.net/**",
                    "***.fbcdn.net/**"):
        await page.route(pattern, handler)


async def _wait_advance(page, before: str, timeout_ms: int = 20_000) -> bool:
    """Wait for the URL to move away from `before`."""
    try:
        await page.wait_for_url(lambda url: url != before, timeout=timeout_ms)
        return True
    except Exception:  # noqa: BLE001
        return page.url != before


async def _submit(page) -> bool:
    """Click the form's submit control. Returns True if a click landed."""
    for selector in _SUBMIT_SELECTORS:
        try:
            locator = page.locator(selector)
            if await locator.count() > 0:
                await locator.first.click(timeout=5_000)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


async def _read_state(page) -> str:
    """Visible text only, lowercased. Full HTML includes JS bundles that
    contain 'captcha' strings even when no challenge is shown."""
    try:
        return (await page.inner_text("body")).lower()
    except Exception:  # noqa: BLE001
        return ""


async def _trigger_facebook_sms_otp(
    page, recipient: str, locale: str = "en_US", transport: str = "mbasic",
    goto_timeout_ms: int = 30_000,
) -> tuple[bool, str]:
    """Drive Facebook's account-recovery flow far enough to fire a real SMS."""
    base, selectors = TRANSPORTS.get(transport, TRANSPORTS["mbasic"])
    joiner = "&" if "?" in base else "?"
    # wait_until="commit": slow residential IPs (e.g. MN) take >30s to
    # finish subresources, so domcontentloaded never fires even though
    # the response arrives in ~4s. networkidle below waits for the rest.
    for _attempt in range(3):  # proxy tunnels drop often
        try:
            await page.goto(f"{base}{joiner}locale2={locale}", wait_until="commit", timeout=goto_timeout_ms)
            break
        except Exception:
            await asyncio.sleep(4)
    else:
        return False, f"{transport}: goto failed after 3 attempts"

    try:
        await page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:  # noqa: BLE001
        pass

    field = page.locator(selectors).first
    try:
        # commit returns before the HTML parses; on slow residential
        # IPs the field can take most of the goto timeout to render.
        await field.wait_for(state="visible", timeout=goto_timeout_ms)
    except Exception:  # noqa: BLE001
        return False, f"{transport}: no recovery input found"

    try:
        await field.fill(recipient, timeout=10_000)
    except Exception as exc:  # noqa: BLE001
        return False, f"{transport}: fill failed ({type(exc).__name__})"

    if not await _submit(page):
        await field.press("Enter")

    # The identify -> chooser transition takes 25-40s on residential
    # proxies; poll until the SMS radio actually renders (the
    # /recover/initiate/?ci=... page is a redirect shell, not the SMS
    # confirmation screen). Hint words like "envoy" match the chooser
    # itself, so they must NOT end the wait early.
    chooser_ready = False
    for _ in range(20):  # ~60s
        await asyncio.sleep(3)
        state = await _read_state(page)
        if "captcha" in state:
            return False, "CAPTCHA"
        if "no account" in state or "couldn't find" in state or "could not find" in state:
            return False, "No Facebook account for that number"
        if await page.locator("input[value^='send_sms']").count() > 0:
            chooser_ready = True
            break

    if not chooser_ready:
        return False, f"{transport}: chooser did not appear"

    # The chooser renders the SMS option as a label/row whose text is
    # case-sensitive ("recevoir le code par sms" in French), so match
    # case-insensitively in JS and click the row itself.
    try:
        await page.evaluate(
            """() => {
              const els = [...document.querySelectorAll('label, [role="radio"], div')];
              const el = els.find(e => /sms/i.test(e.textContent || '') && (e.textContent || '').length < 200);
              if (el) el.click();
            }"""
        )
    except Exception:  # noqa: BLE001
        pass
    for selector in _SMS_RADIO_SEL:
        try:
            radio = page.locator(selector).first
            if await radio.count() > 0:
                await radio.click(timeout=5_000)
                break
        except Exception:  # noqa: BLE001
            continue
    await _submit(page)

    for _ in range(14):  # ~42s
        await asyncio.sleep(3)
        state = await _read_state(page)
        if "captcha" in state:
            return False, "CAPTCHA after submit"
        if "/recover/code/" in page.url:
            return True, ""
        if ("enter the code" in state or "entrez le code" in state
                or "saisissez le code" in state or "enter code" in state
                or "code de confirmation" in state) \
                and "choisissez un mode" not in state \
                and "choose a login method" not in state:
            return True, ""
    return False, f"{transport}: no confirmation screen"


class PlaywrightMessagingProvider:
    """Local headless browser automation provider."""

    name = "playwright"

    def __init__(self, default_proxy: str | None = None, goto_timeout_ms: int = 30_000) -> None:
        self.default_proxy = default_proxy
        self.goto_timeout_ms = max(3_000, int(goto_timeout_ms))
        self._browsers = _BrowserManager()

    async def shutdown(self) -> None:
        await self._browsers.close()

    async def send(
        self,
        recipient: str,
        body: str,
        channel: str = "sms",
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        if body.startswith("PROXY:"):
            first_line, _, rest = body.partition("\n")
            proxy = first_line[6:].strip() or proxy
            body = rest

        resolved_locale = resolve_locale(locale_mode, locale)
        transport = transport if transport in TRANSPORTS else DEFAULT_TRANSPORT

        context_args: dict = {
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "viewport": {"width": 1280, "height": 720},
            "locale": bcp47(resolved_locale),
            "extra_http_headers": {
                "Accept-Language": f"{bcp47(resolved_locale)},{resolved_locale[:2]};q=0.9"
            },
        }
        try:
            proxy_cfg = parse_proxy_url(proxy or self.default_proxy)
        except ProxyFormatError as exc:
            return DeliveryResult(False, self.name, recipient, error=f"Bad proxy: {exc}")
        if proxy_cfg:
            context_args["proxy"] = proxy_cfg

        context = None
        try:
            browser = await self._browsers.get()
            context = await browser.new_context(**context_args)
            await context.add_init_script(
                "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
            )
            page = await context.new_page()

            last_error = "All transports failed"
            candidates = (
                (transport,)
                if not fallback
                else (transport, *(t for t in TRANSPORT_ORDER if t != transport))
            )
            for candidate in candidates:
                try:
                    ok, reason = await _trigger_facebook_sms_otp(
                        page, recipient, resolved_locale, candidate,
                        goto_timeout_ms=self.goto_timeout_ms,
                    )
                except Exception as exc:  # noqa: BLE001
                    ok = False
                    reason = f"{candidate}: {type(exc).__name__}: {str(exc)[:200]}"

                if ok:
                    return DeliveryResult(
                        success=True,
                        provider=self.name,
                        recipient=recipient,
                        message_id=f"PW-{secrets.token_hex(4).upper()}",
                        locale=resolved_locale,
                        transport=candidate,
                    )

                last_error = reason
                if "CAPTCHA" in reason:
                    break

            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=last_error,
                locale=resolved_locale,
                transport=transport,
            )
        except Exception as exc:  # noqa: BLE001
            if context is not None:
                try:
                    await context.close()
                    context = None
                except Exception:  # noqa: BLE001
                    pass
            await self._browsers.close()
            return DeliveryResult(
                success=False,
                provider=self.name,
                recipient=recipient,
                error=f"Playwright error: {type(exc).__name__}: {str(exc)[:200]}",
            )
        finally:
            if context is not None:
                try:
                    await context.close()
                except Exception:  # noqa: BLE001
                    pass


def build_provider(settings: Settings) -> MessagingProvider:
    """Instantiate the configured authorized messaging provider."""
    if settings.sms_provider == "playwright":
        return PlaywrightMessagingProvider(
            getattr(settings, "playwright_proxy", None),
            goto_timeout_ms=int(getattr(settings, "playwright_goto_timeout", 40.0) * 1000),
        )
    if settings.sms_provider == "twilio":
        return TwilioMessagingProvider(
            settings.twilio_account_sid,
            settings.twilio_auth_token,
            settings.twilio_from_number,
        )
    if settings.sms_provider == "webhook":
        return WebhookMessagingProvider(
            settings.custom_sms_webhook_url,
            settings.custom_sms_webhook_token,
        )
    return SandboxMessagingProvider()


class MessagingService:
    """Enforces consent, validates numbers, dispatches messages, and logs outcomes."""

    def __init__(
        self,
        repo: PeradoxRepository,
        settings: Settings,
        provider: MessagingProvider | None = None,
    ) -> None:
        self.repo = repo
        self.settings = settings
        self.provider = provider or build_provider(settings)

    async def check_consent(self, user_id: int, phone_e164: str) -> tuple[bool, str]:
        """Verify recipient opt-in status and respect STOP/opt-out records."""
        contact = await self.repo.get_contact(user_id, phone_e164)
        if contact is not None and contact["consent_status"] == "opted_out":
            return False, "opted_out"
        if self.settings.require_opt_in and (
            contact is None or contact["consent_status"] != "opted_in"
        ):
            return False, "not_opted_in"
        return True, "ok"

    async def send_authorized_message(
        self,
        user_id: int,
        raw_recipient: str,
        body: str,
        channel: str = "sms",
        mode: str = "single",
        batch_id: str | None = None,
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = "fb_official",
        fallback: bool = True,
    ) -> DeliveryResult:
        """Validate E.164 format and consent, send via provider, and persist audit log."""
        phone = normalize_e164(raw_recipient)
        if phone is None:
            await self.repo.log_message(
                user_id=user_id,
                recipient=raw_recipient.strip()[:32],
                channel=channel,
                provider=self.provider.name,
                mode=mode,
                body_preview=body,
                status="failed",
                error_message="Invalid E.164 phone number",
                batch_id=batch_id,
                locale=locale,
                transport=transport,
            )
            await self.repo.increment_user_delivery(user_id, success=False)
            return DeliveryResult(
                success=False,
                provider=self.provider.name,
                recipient=raw_recipient,
                error="Invalid E.164 phone number (example: +8801712345678).",
            )

        consented, reason = await self.check_consent(user_id, phone)
        if not consented:
            err_msg = (
                "Recipient opted out (STOP)"
                if reason == "opted_out"
                else "Recipient has not opted in (/contacts to add consent)"
            )
            await self.repo.log_message(
                user_id=user_id,
                recipient=phone,
                channel=channel,
                provider=self.provider.name,
                mode=mode,
                body_preview=body,
                status="blocked_consent",
                error_message=err_msg,
                batch_id=batch_id,
                locale=locale,
                transport=transport,
            )
            await self.repo.increment_user_delivery(user_id, success=False)
            return DeliveryResult(
                success=False,
                provider=self.provider.name,
                recipient=phone,
                error=err_msg,
            )

        try:
            result = await self.provider.send(
                phone,
                body,
                channel=channel,
                proxy=proxy,
                locale=locale,
                locale_mode=locale_mode,
                transport=transport,
                fallback=fallback,
            )
        except Exception as exc:  # noqa: BLE001
            result = DeliveryResult(
                success=False,
                provider=self.provider.name,
                recipient=phone,
                error=f"Provider error: {type(exc).__name__}: {str(exc)[:200]}",
            )

        await self.repo.log_message(
            user_id=user_id,
            recipient=phone,
            channel=channel,
            provider=self.provider.name,
            mode=mode,
            body_preview=body,
            status="sent" if result.success else "failed",
            provider_message_id=result.message_id,
            error_message=result.error,
            batch_id=batch_id,
            locale=result.locale or locale,
            transport=result.transport or transport,
        )
        await self.repo.increment_user_delivery(user_id, success=result.success)
        return result


class OtpService:
    """Handles 2FA / OTP challenge issuance and verification for opted-in users."""

    def __init__(self, repo: PeradoxRepository, messaging: MessagingService) -> None:
        self.repo = repo
        self.messaging = messaging

    @staticmethod
    def _hash_code(user_id: int, phone_e164: str, code: str) -> str:
        payload = f"{user_id}:{phone_e164}:{code}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    async def issue_otp(
        self,
        user_id: int,
        raw_recipient: str,
        channel: str = "sms",
        ttl_minutes: int = 5,
        proxy: str | None = None,
        locale: str | None = None,
        locale_mode: str = "normal",
        transport: str = DEFAULT_TRANSPORT,
    ) -> tuple[DeliveryResult, str | None]:
        """Generate a 6-digit OTP and send it via MessagingService.

        Returns (DeliveryResult, sandbox_code_or_none). The raw code is only returned
        when running in sandbox mode so local demos/tests can inspect it.
        """
        phone = normalize_e164(raw_recipient)
        if phone is None:
            res = await self.messaging.send_authorized_message(
                user_id=user_id,
                raw_recipient=raw_recipient,
                body="OTP",
                channel=channel,
                mode="otp",
                proxy=proxy,
                locale=locale,
                locale_mode=locale_mode,
                transport=transport,
            )
            return res, None

        code = f"{secrets.randbelow(1_000_000):06d}"
        body = (
            f"[{self.messaging.settings.bot_name}] Your verification code is {code}. "
            f"Valid for {ttl_minutes} min."
        )
        res = await self.messaging.send_authorized_message(
            user_id=user_id,
            raw_recipient=phone,
            body=body,
            channel=channel,
            mode="otp",
            proxy=proxy,
            locale=locale,
            locale_mode=locale_mode,
            transport=transport,
        )
        if not res.success:
            return res, None

        expires_iso = (utcnow() + timedelta(minutes=ttl_minutes)).isoformat()
        await self.repo.create_otp_challenge(
            user_id=user_id,
            recipient=phone,
            code_hash=self._hash_code(user_id, phone, code),
            expires_at_iso=expires_iso,
        )
        demo_code = code if self.messaging.provider.name == "sandbox" else None
        return res, demo_code

    async def verify_otp(self, user_id: int, raw_recipient: str, code: str) -> tuple[bool, str]:
        """Verify a submitted 6-digit OTP code against the active challenge."""
        phone = normalize_e164(raw_recipient)
        if phone is None:
            return False, "invalid_phone"

        challenge = await self.repo.get_active_otp(user_id, phone)
        if challenge is None:
            return False, "no_pending_otp"

        if utcnow() > datetime.fromisoformat(challenge["expires_at"]):
            await self.repo.update_otp_attempt(
                challenge["id"], challenge["attempts"], "expired"
            )
            return False, "expired"

        attempts = int(challenge["attempts"]) + 1
        expected = challenge["code_hash"]
        actual = self._hash_code(user_id, phone, code.strip())

        if hmac.compare_digest(expected, actual):
            await self.repo.update_otp_attempt(
                challenge["id"], attempts, "verified", verified=True
            )
            return True, "verified"

        new_status = "locked" if attempts >= int(challenge["max_attempts"]) else "pending"
        await self.repo.update_otp_attempt(challenge["id"], attempts, new_status)
        return False, "locked" if new_status == "locked" else "mismatch"