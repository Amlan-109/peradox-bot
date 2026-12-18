"""Authorized messaging providers, opt-in consent guard, and 2FA OTP service."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import re
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
import httpx

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository, utcnow
from peradox.locales import bcp47, resolve_locale
from peradox.services.proxy_check import ProxyFormatError, parse_proxy
from peradox.transports import DEFAULT_TRANSPORT, TRANSPORT_ORDER, TRANSPORTS

logger = logging.getLogger("peradox.messaging")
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
        self, recipient: str, body: str, channel: str = "sms", proxy: str | None = None,
        locale: str | None = None, locale_mode: str = "normal", transport: str = "fb_official",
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
    "--disable-software-rasterizer",
    "--disable-blink-features=AutomationControlled",
    "--disable-features=TranslateUI,BackForwardCache,MediaRouter",
    "--js-flags=--max-old-space-size=256",
]

_RECOVERY_URL = TRANSPORTS["mbasic"][0]  # kept for back-compat

_BLOCK_LIGHT = {"image", "media", "font", "stylesheet", "script"}
_BLOCK_HEAVY = {"image", "media", "font"}

_STEALTH_JS = "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"

# Slow residential proxies need most of a minute for a single page.
_DEFAULT_ATTEMPT_TIMEOUT_S = 60.0
_DEFAULT_GOTO_TIMEOUT_MS = 40_000
_MAX_SENDS_PER_BROWSER = 400


def _make_router(light: bool):
    """Drop subresources. Text-only transports also drop CSS and JS."""
    blocked = _BLOCK_LIGHT if light else _BLOCK_HEAVY

    async def _router(route):
        try:
            if route.request.resource_type in blocked:
                await route.abort()
            else:
                await route.continue_()
        except Exception:  # noqa: BLE001
            pass

    return _router


class _BrowserManager:
    """One long-lived Chromium, recycled on demand and on a send budget."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._lock = asyncio.Lock()
        self._sends = 0
        self._generation = 0

    @property
    def generation(self) -> int:
        return self._generation

    async def get(self):
        async with self._lock:
            if self._browser is None or not self._browser.is_connected():
                await self._launch_locked()
            return self._browser

    async def _launch_locked(self) -> None:
        from playwright.async_api import async_playwright

        await self._stop_locked()
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=True, args=_LAUNCH_ARGS)
        self._sends = 0
        self._generation += 1

    async def _stop_locked(self) -> None:
        browser, pw = self._browser, self._pw
        self._browser = None
        self._pw = None
        if browser is not None:
            try:
                await browser.close()
            except Exception:  # noqa: BLE001
                pass
        if pw is not None:
            try:
                await pw.stop()
            except Exception:  # noqa: BLE001
                pass

    async def release(self) -> None:
        """Called after every attempt; retires the browser before it grows stale."""
        async with self._lock:
            self._sends += 1
            if self._sends >= _MAX_SENDS_PER_BROWSER and self._browser is not None:
                await self._stop_locked()

    async def recycle(self, generation: int) -> None:
        """Relaunch, but only if another worker hasn't already done it."""
        async with self._lock:
            if self._generation == generation:
                await self._launch_locked()

    async def close(self) -> None:
        async with self._lock:
            await self._stop_locked()


class _ContextBank:
    """A few shared contexts, each carrying many concurrent pages.

    One context per number is too heavy at 40+ parallel sends, so contexts are
    shared. A context is only thrown away on a real error, never on a timeout,
    because dropping it would kill its sibling pages mid-flight.
    """

    def __init__(self, size: int, recycle_every: int) -> None:
        self._slots: asyncio.Queue[int] = asyncio.Queue()
        for slot in range(max(1, size)):
            self._slots.put_nowait(slot)
        self._contexts: dict[int, tuple[tuple, object]] = {}
        self._uses: dict[int, int] = {}
        self._recycle_every = max(1, recycle_every)

    async def acquire(self, key: tuple, factory):
        """Take a slot and a context for it, building the context if needed."""
        slot = await self._slots.get()
        try:
            existing = self._contexts.get(slot)
            if (
                existing is not None
                and existing[0] == key
                and self._uses.get(slot, 0) < self._recycle_every
            ):
                self._uses[slot] = self._uses.get(slot, 0) + 1
                return slot, existing[1]
            await self._drop(slot)
            context = await factory()
            self._contexts[slot] = (key, context)
            self._uses[slot] = 0
            return slot, context
        except Exception:
            self._slots.put_nowait(slot)
            raise

    def release(self, slot: int) -> None:
        self._slots.put_nowait(slot)

    async def _drop(self, slot: int) -> None:
        existing = self._contexts.pop(slot, None)
        self._uses.pop(slot, None)
        if existing is not None:
            try:
                await existing[1].close()
            except Exception:  # noqa: BLE001
                pass

    async def drop(self, slot: int) -> None:
        await self._drop(slot)

    async def drop_all(self) -> None:
        for slot in list(self._contexts):
            await self._drop(slot)


async def _body_text(page) -> str:
    try:
        return await page.inner_text("body", timeout=2_000)
    except Exception:  # noqa: BLE001
        return ""


_RESULT_RE = (
    "sent a code|we sent|enter the code|captcha|could not find|couldn't find|no account"
)

_COOKIE_SELECTORS = (
    "[data-cookiebanner='accept_button']",
    "[aria-label='Allow all cookies']",
    "[aria-label='Only allow essential cookies']",
    "button:has-text('Allow all cookies')",
    "button:has-text('Only allow essential cookies')",
)


async def _dismiss_cookies(page) -> None:
    """Clear Facebook's consent interstitial; it hides the phone field."""
    for selector in _COOKIE_SELECTORS:
        try:
            button = page.locator(selector).first
            if await button.count() and await button.is_visible():
                await button.click(timeout=1_500)
                return
        except Exception:  # noqa: BLE001
            continue


async def _wait_marker(page, pattern: str = _RESULT_RE, timeout_ms: int = 5_000) -> None:
    """Return as soon as the page says something, instead of sleeping blind."""
    try:
        await page.wait_for_function(
            "p => new RegExp(p, 'i').test(document.body.innerText)", arg=pattern,
            timeout=timeout_ms,
        )
    except Exception:  # noqa: BLE001
        pass


async def _submit(page, timeout_ms: int = 8_000) -> bool:
    try:
        await page.locator(
            "input[type='submit'], button[type='submit'], [role='button'][type='submit']"
        ).first.click(timeout=timeout_ms)
        return True
    except Exception:  # noqa: BLE001
        return False


async def _trigger_facebook_sms_otp(
    page,
    recipient: str,
    locale: str = "en_US",
    transport: str = "mbasic",
    goto_timeout_ms: int = _DEFAULT_GOTO_TIMEOUT_MS,
) -> tuple[bool, str]:
    """Drive Facebook's account-recovery flow far enough to fire a real SMS."""
    base, selectors = TRANSPORTS.get(transport, TRANSPORTS["mbasic"])
    try:
        await page.goto(
            f"{base}?locale={locale}", wait_until="domcontentloaded", timeout=goto_timeout_ms
        )
    except Exception:  # noqa: BLE001
        return False, f"timeout: {transport} page did not load"

    await _dismiss_cookies(page)

    field = page.locator(selectors).first
    try:
        await page.goto(
            f"{base}?locale={locale}", wait_until="domcontentloaded", timeout=goto_timeout_ms
        )
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        code = ""
        for marker in ("net::ERR_", "ERR_"):
            index = message.find(marker)
            if index != -1:
                code = message[index:].split()[0].rstrip(",)")
                break
        return False, f"{transport} load failed: {code or type(exc).__name__}"

    try:
        await field.fill(recipient)
    except Exception:  # noqa: BLE001
        return False, f"could not type the number ({transport})"

    if not await _submit(page):
        return False, f"submit not clickable ({transport})"

    await _wait_marker(page)
    text = (await _body_text(page)).lower()

    # A confirmation is proof the SMS left; check it before anything else.
    if any(m in text for m in ("sent a code", "we sent", "enter the code")):
        return True, ""
    if "captcha" in text:
        return False, "Facebook served a CAPTCHA"
    if any(
        m in text
        for m in ("no account", "couldn't find", "could not find", "not find your account")
    ):
        return False, "No Facebook account for that number"

    # Pick the SMS channel when the chooser appears.
    try:
        chooser = page.locator("xpath=//label[contains(., 'SMS')] | //input[@value='sms']")
        if await chooser.count() > 0:
            await chooser.first.click(timeout=5_000)
            await _submit(page, 6_000)
            await _wait_marker(page, "sent a code|we sent|enter the code|captcha", 6_000)
    except Exception:  # noqa: BLE001
        pass

    text = (await _body_text(page)).lower()
    if any(m in text for m in ("sent a code", "we sent", "enter the code")):
        return True, ""
    if "captcha" in text:
        return False, "Facebook served a CAPTCHA after submit"
    return False, f"SMS code not confirmed as sent ({transport})"


_FINAL_REASONS = ("No Facebook account", "CAPTCHA", "exceeded")


class PlaywrightMessagingProvider:
    """Local headless browser automation provider."""

    name = "playwright"

    def __init__(
        self,
        default_proxy: str | None = None,
        concurrency: int = 30,
        context_reuse: int = 100,
        attempt_timeout: float = _DEFAULT_ATTEMPT_TIMEOUT_S,
        goto_timeout_ms: int = _DEFAULT_GOTO_TIMEOUT_MS,
    ) -> None:
        self.default_proxy = default_proxy
        self._browsers = _BrowserManager()
        self._bank = _ContextBank(max(1, min(8, concurrency // 8 or 1)), context_reuse)
        self._page_sem = asyncio.Semaphore(max(1, concurrency))
        self._attempt_timeout = attempt_timeout
        self._goto_timeout_ms = goto_timeout_ms

    async def warm(self) -> None:
        """Launch Chromium ahead of the first send so the user doesn't pay for it."""
        try:
            await self._browsers.get()
        except Exception as exc:  # noqa: BLE001
            logger.warning("browser prewarm failed: %s", exc)

    async def shutdown(self) -> None:
        await self._bank.drop_all()
        await self._browsers.close()

    def _context_args(self, proxy: str | None, locale: str) -> dict:
        args: dict = {
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "viewport": {"width": 800, "height": 600},
            "locale": bcp47(locale),
            "extra_http_headers": {
                "Accept-Language": f"{bcp47(locale)},{locale[:2]};q=0.9"
            },
        }
        cfg = parse_proxy_url(proxy or self.default_proxy)
        if cfg:
            args["proxy"] = cfg
        return args

    async def _new_context(self, context_args: dict, light: bool):
        browser = await self._browsers.get()
        context = await browser.new_context(**context_args)
        await context.route("**/*", _make_router(light))
        await context.add_init_script(_STEALTH_JS)
        return context

    async def probe_page(self, proxy: str | None = None) -> tuple[bool, float, str]:
        """Load the recovery page through the proxy and time it. False = unusable."""
        try:
            context_args = self._context_args(proxy, "en_US")
        except ProxyFormatError as exc:
            return False, 0.0, f"bad proxy: {exc}"
        started = time.perf_counter()
        slot = None
        page = None
        try:
            slot, context = await self._bank.acquire(
                (proxy or self.default_proxy, "en_US", True),
                lambda: self._new_context(context_args, True),
            )
            page = await context.new_page()
            await page.goto(
                f"{TRANSPORTS['mbasic'][0]}?locale=en_US",
                wait_until="domcontentloaded",
                timeout=self._goto_timeout_ms,
            )
            elapsed = time.perf_counter() - started
            body = (await _body_text(page)).lower()
            if not any(m in body for m in ("phone", "email", "identify", "search")):
                return False, elapsed, "page loaded but had no input field"
            return True, elapsed, f"{elapsed:.1f}s"
        except Exception as exc:  # noqa: BLE001
            return False, time.perf_counter() - started, f"{type(exc).__name__}: {str(exc)[:60]}"
        finally:
            if page is not None:
                try:
                    await page.close()
                except Exception:  # noqa: BLE001
                    pass
            if slot is not None:
                self._bank.release(slot)

    async def _attempt(
        self, recipient: str, locale: str, transport: str, context_args: dict, proxy: str | None
    ) -> tuple[bool, str]:
        """One transport. A page error never kills the pool."""
        light = transport != "official"
        generation = self._browsers.generation
        slot = None
        page = None
        try:
            slot, context = await self._bank.acquire(
                (proxy or self.default_proxy, locale, light),
                lambda: self._new_context(context_args, light),
            )
            page = await context.new_page()
            return await asyncio.wait_for(
                _trigger_facebook_sms_otp(
                    page, recipient, locale, transport, self._goto_timeout_ms
                ),
                timeout=self._attempt_timeout,
            )
        except asyncio.TimeoutError:
            # Keep the context: its siblings are still mid-flight.
            return False, f"timeout: {transport} exceeded {self._attempt_timeout:.0f}s"
        except Exception as exc:  # noqa: BLE001
            message = str(exc)
            if "Executable doesn't exist" in message:
                return False, "Chromium not installed (run: playwright install chromium)"
            if "closed" in message.lower():
                if slot is not None:
                    await self._bank.drop(slot)
                await self._browsers.recycle(generation)
            return False, f"{transport}: {type(exc).__name__}: {message[:70]}"
        finally:
            if page is not None:
                try:
                    await asyncio.shield(page.close())
                except Exception:  # noqa: BLE001
                    pass
            if slot is not None:
                self._bank.release(slot)
            await self._browsers.release()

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
        # Legacy "PROXY:<host:port>\n..." prefix still honoured, then stripped.
        if body.startswith("PROXY:"):
            first_line, _, rest = body.partition("\n")
            proxy = first_line[6:].strip() or proxy
            body = rest
        resolved_locale = resolve_locale(locale_mode, locale)
        transport = transport if transport in TRANSPORTS else DEFAULT_TRANSPORT

        try:
            context_args = self._context_args(proxy, resolved_locale)
        except ProxyFormatError as exc:
            return DeliveryResult(False, self.name, recipient, error=f"Bad proxy: {exc}")

        order = [transport]
        if fallback:
            order.append("mbasic")
        order = list(dict.fromkeys(order))

        reason = "No transport attempted"
        async with self._page_sem:
            for candidate in order:
                ok, reason = await self._attempt(
                    recipient, resolved_locale, candidate, context_args, proxy
                )
                if ok:
                    return DeliveryResult(
                        success=True,
                        provider=self.name,
                        recipient=recipient,
                        message_id=f"PW-{secrets.token_hex(4).upper()}",
                        locale=resolved_locale,
                        transport=candidate,
                    )
                if any(tag in reason for tag in _FINAL_REASONS):
                    break

        return DeliveryResult(
            success=False,
            provider=self.name,
            recipient=recipient,
            error=reason,
            locale=resolved_locale,
            transport=transport,
        )


def build_provider(settings: Settings) -> MessagingProvider:
    """Instantiate the configured authorized messaging provider."""
    if settings.sms_provider == "playwright":
        return PlaywrightMessagingProvider(
            getattr(settings, "playwright_proxy", None),
            getattr(settings, "bulk_concurrency", 30),
            getattr(settings, "context_reuse", 100),
            getattr(settings, "playwright_timeout", _DEFAULT_ATTEMPT_TIMEOUT_S),
            int(getattr(settings, "playwright_goto_timeout", 40.0) * 1000),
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
                error=f"Provider error: {type(exc).__name__}: {str(exc)[:80]}",
            )
        asyncio.create_task(
            self._persist(
                user_id, phone, channel, mode, body, result, batch_id, locale, transport
            )
        )
        return result

    async def _persist(
        self,
        user_id: int,
        recipient: str,
        channel: str,
        mode: str,
        body: str,
        result: DeliveryResult,
        batch_id: str | None,
        locale: str | None,
        transport: str,
    ) -> None:
        """Write the audit log off the reply path."""
        try:
            await self.repo.log_message(
                user_id=user_id,
                recipient=recipient,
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
        except Exception as exc:  # noqa: BLE001
            logger.warning("log write failed for %s: %s", recipient, exc)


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
            await self.repo.update_otp_attempt(challenge["id"], challenge["attempts"], "expired")
            return False, "expired"

        attempts = int(challenge["attempts"]) + 1
        expected = challenge["code_hash"]
        actual = self._hash_code(user_id, phone, code.strip())

        if hmac.compare_digest(expected, actual):
            await self.repo.update_otp_attempt(challenge["id"], attempts, "verified", verified=True)
            return True, "verified"

        new_status = "locked" if attempts >= int(challenge["max_attempts"]) else "pending"
        await self.repo.update_otp_attempt(challenge["id"], attempts, new_status)
        return False, "locked" if new_status == "locked" else "mismatch"