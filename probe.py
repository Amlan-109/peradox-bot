"""Standalone chain probe. One number, verbose. Run: python probe.py +223XXXXXXXX"""

import asyncio
import sys

import httpx

from peradox.config import Settings
from peradox.engine.trigger import INITIATE, IDENTIFY, classify, parse_ars
from peradox.services.proxy_check import parse_gateway

UA = (
    "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)


def show(label: str, r: httpx.Response) -> None:
    print(f"\n--- {label}")
    print(f"  status   : {r.status_code}")
    print(f"  url      : {r.url}")
    print(f"  location : {r.headers.get('location')}")
    print(f"  cookies  : {dict(r.cookies)}")
    print(f"  ars      : {parse_ars(r.text)}")
    print(f"  body[0:300]: {r.text[:300]!r}")


async def main(number: str) -> None:
    settings = Settings.from_env()
    raw = settings.playwright_proxy
    print(f"proxy: {raw or '(none — direct)'}")
    gateway = parse_gateway(raw) if raw else None
    proxy_url = gateway.url("probe01", type("G", (), {"proxy_cc": "ML"})()) if gateway else None
    print(f"url  : {proxy_url}")

    headers = {"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9", "Accept": "*/*"}
    async with httpx.AsyncClient(
        proxy=proxy_url, follow_redirects=False, timeout=20.0, headers=headers
    ) as client:
        client.cookies.set("locale", "fr_FR")

        r1 = await client.get(f"{IDENTIFY}?ctx=recover&locale=fr_FR", follow_redirects=True)
        show("GET identify (followed)", r1)
        ars = parse_ars(r1.text)
        if not ars:
            print("\n!! no ars from GET — trying POST")
            r1b = await client.post(
                f"{IDENTIFY}?ctx=recover&locale=fr_FR",
                data={"ctx": "recover", "email": number, "did_submit": "Search"},
                follow_redirects=True,
            )
            show("POST identify (followed)", r1b)
            ars = parse_ars(r1b.text)

        if not ars:
            print("\nVERDICT: identify gave no ars. Chain cannot proceed.")
            return
        print(f"\nars = {ars}")

        r2 = await client.post(
            f"{INITIATE}?ars={ars}&rm=sms&spc=0&fl=default_recover&wsr=0&__a=1",
            data={"recover_method": "sms", "rm": "sms", "ars": ars},
            follow_redirects=False,
        )
        show("POST initiate", r2)
        out = classify(r2.status_code, r2.text, r2.headers.get("location"))
        print(f"\nVERDICT: {out.state}")


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "+223700000000"))