import pathlib
import re

repo = pathlib.Path("peradox/db/repository.py")
src = repo.read_text(encoding="utf-8")

if "fetch_running_batch" in src:
    print("repository: already present")
else:
    anchor = "    async def pending_targets("
    if anchor not in src:
        raise SystemExit("anchor missing - paste the full repository.py instead")
    method = (
        "    async def fetch_running_batch(self, user_id: int) -> dict[str, Any] | None:\n"
        "        return await self.conn.fetchone(\n"
        '            "SELECT * FROM batches WHERE user_id = ? AND status = \'running\' "\n'
        '            "ORDER BY created_at DESC LIMIT 1",\n'
        "            (user_id,),\n"
        "        )\n\n"
    )
    repo.write_text(src.replace(anchor, method + anchor, 1), encoding="utf-8")
    print("repository: method inserted")

if "from typing import Any" not in src:
    repo.write_text(
        repo.read_text(encoding="utf-8").replace(
            "from datetime import datetime, timezone",
            "from datetime import datetime, timezone\nfrom typing import Any",
            1,
        ),
        encoding="utf-8",
    )
    print("repository: typing import added")

bulk = pathlib.Path("peradox/handlers/bulk.py")
text = bulk.read_text(encoding="utf-8")

if "if hasattr(" in text:
    text = re.sub(
        r"running = await svc\.repo\.fetch_running_batch\(.*?else None",
        'running = await svc.repo.fetch_running_batch(user["user_id"])',
        text,
        count=1,
        flags=re.S,
    )
    bulk.write_text(text, encoding="utf-8")
    print("bulk: hasattr guard removed")
else:
    print("bulk: guard already absent")

if "from typing import Any" not in text:
    bulk.write_text(
        bulk.read_text(encoding="utf-8").replace(
            "import asyncio", "import asyncio\nfrom typing import Any", 1
        ),
        encoding="utf-8",
    )
    print("bulk: typing import added")