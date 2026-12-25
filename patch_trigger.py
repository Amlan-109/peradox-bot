import io
p = "peradox/services/messaging.py"
t = io.open(p, encoding="utf-8").read().replace("\r\n", "\n")

old_submit = '''_SUBMIT_SELECTORS = (
    "form button[type='submit']",
    "form [role='button']",
    "input[type='submit']",
    "xpath=//button[contains(., 'Continue')]",
    "xpath=//div[@role='button'][contains(., 'Rechercher')]",
    "xpath=//button[contains(., 'Rechercher')]",
    "xpath=//div[@role='button'][contains(., 'Continuer')]",
    "xpath=//button[contains(., 'Continuer')]",
    "xpath=//div[@role='button'][contains(., 'Search')]",
    "xpath=//div[@role='button'][contains(., 'Continue')]",
)'''
new_submit = '''_SUBMIT_SELECTORS = (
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
)'''
assert old_submit in t
t = t.replace(old_submit, new_submit)

old_flow = '''    before = page.url
    try:
        await field.fill(recipient, timeout=10_000)
    except Exception as exc:  # noqa: BLE001
        return False, f"{transport}: fill failed ({type(exc).__name__})"

    await field.press("Enter")
    advanced = await _wait_advance(page, before)
    if not advanced and await _submit(page):
        advanced = await _wait_advance(page, before)
    if not advanced:
        return False, f"{transport}: form did not submit"

    try:
        await page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:  # noqa: BLE001
        pass

    state = await _read_state(page)
    if "captcha" in state:
        return False, "CAPTCHA"
    if "no account" in state or "couldn't find" in state or "could not find" in state:
        return False, "No Facebook account for that number"

    try:
        chooser = page.locator(_CHOOSER_SEL)
        if await chooser.count() > 0:
            await chooser.first.click(timeout=5_000)
            await _submit(page)
            try:
                await page.wait_for_load_state("networkidle", timeout=15_000)
            except Exception:  # noqa: BLE001
                pass
            state = await _read_state(page)
    except Exception:  # noqa: BLE001
        pass

    if "captcha" in state:
        return False, "CAPTCHA after submit"
    if any(hint in state for hint in _SMS_HINTS):
        return True, ""
    if page.url != before:
        return True, ""
    return False, f"{transport}: no confirmation screen"'''
new_flow = '''    try:
        await field.fill(recipient, timeout=10_000)
    except Exception as exc:  # noqa: BLE001
        return False, f"{transport}: fill failed ({type(exc).__name__})"

    if not await _submit(page):
        await field.press("Enter")

    # The identify -> chooser transition takes 25-40s on residential
    # proxies; poll instead of trusting the first URL change (the
    # /recover/initiate/?ci=... page is a redirect shell, not the SMS
    # confirmation screen).
    chooser_ready = False
    state = ""
    for _ in range(17):  # ~51s
        await asyncio.sleep(3)
        state = await _read_state(page)
        if "captcha" in state:
            return False, "CAPTCHA"
        if "no account" in state or "couldn't find" in state or "could not find" in state:
            return False, "No Facebook account for that number"
        if "/recover/code" in page.url or any(h in state for h in _SMS_HINTS):
            return True, ""
        if await page.locator("input[value^='send_sms']").count() > 0:
            chooser_ready = True
            break

    if not chooser_ready:
        return False, f"{transport}: chooser did not appear"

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
        if "/recover/code" in page.url or any(h in state for h in _SMS_HINTS):
            return True, ""
    return False, f"{transport}: no confirmation screen"'''
assert old_flow in t
t = t.replace(old_flow, new_flow)

io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("patched")