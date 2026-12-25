import asyncio, time
from peradox.services.messaging import _install_fbcdn_fix
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        await _install_fbcdn_fix(page)
        await page.goto("https://www.facebook.com/login/identify/?ctx=recover", wait_until="domcontentloaded", timeout=40000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        data = await page.evaluate("""() => {
          const out = [];
          document.querySelectorAll('input').forEach((el, i) => {
            const r = el.getBoundingClientRect();
            const form = el.closest('form');
            out.push({
              i, id: el.id || null, name: el.getAttribute('name'), type: el.type,
              placeholder: el.placeholder || null, visible: r.width > 0 && r.height > 0,
              form_action: form ? (form.getAttribute('action') || '').slice(0, 120) : null,
              form_id: form ? form.id : null,
            });
          });
          return out;
        }""")
        for d in data:
            print(d)
        print("\n--- forms ---")
        forms = await page.evaluate("""() => [...document.querySelectorAll('form')].map(f => ({
          id: f.id, action: (f.getAttribute('action')||'').slice(0,150),
          method: f.method, inputs: f.querySelectorAll('input').length,
          text: (f.innerText||'').slice(0,120).replace(/\\n/g, ' | ')
        }))""")
        for f in forms:
            print(f)
        await browser.close()

asyncio.run(main())