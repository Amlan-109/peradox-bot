"""One-off: seed a stock of paid keys. Run once with the bot's own env."""

import asyncio
import os
import sys
from collections import Counter

from peradox.config import Settings
from peradox.db.database import Database
from peradox.db.repository import PeradoxRepository
from peradox.services.subscription import SubscriptionService

BATCHES = (("7d", 7, 200), ("15d", 15, 150), ("30d", 30, 50))
STOCK_FILE = "keys_stock.csv"


async def main() -> None:
    settings = Settings.from_env()
    settings.ensure_directories()
    target = settings.database_url or str(settings.database_path)
    print(f"Database: {target}")

    db = Database(settings.database_path, database_url=settings.database_url)
    repo = PeradoxRepository(await db.connect())
    subs = SubscriptionService(repo, settings)

    existing = await repo.count_unsold_keys()
    if existing:
        print(f"Stock already present: {existing}")
        if os.getenv("SEED_FORCE", "").lower() not in {"1", "true", "yes"}:
            print("Set SEED_FORCE=1 to add another batch anyway.")
            await db.close()
            return

    made: Counter[str] = Counter()
    lines: list[str] = []
    for code, days, count in BATCHES:
        for _ in range(count):
            row = await subs.create_key(
                plan_name=code, duration_days=days, quota_limit=None, created_by=None
            )
            lines.append(f"{code},{row['key_code']},{days}")
            made[code] += 1

    with open(STOCK_FILE, "w", encoding="utf-8") as fp:
        fp.write("plan,key,days\n" + "\n".join(lines) + "\n")
    await db.close()

    print(f"Seeded {sum(made.values())} keys -> {STOCK_FILE}")
    for code, n in made.items():
        print(f"  {code}: {n}")


if sys.platform == "win32":
    # psycopg async cannot use the Windows Proactor loop.
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
else:
    asyncio.run(main())