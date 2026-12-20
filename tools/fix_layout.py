import pathlib
import re

repo = pathlib.Path("peradox/db/repository.py")
src = repo.read_text(encoding="utf-8")

if "fetch_running_batch" in src:
    print("repository: already present")
else:
    anchor = "    async def pending_targets("
    if anchor not in src:
        raise SystemExit("anchor missing - paste the full repository.py")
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

bulk = pathlib.Path("peradox/handlers/bulk.py")
text = bulk.read_text(encoding="utf-8")

stray = re.compile(r"\n?    async def fetch_running_batch\(.*?\n        \)\n", re.S)
if stray.search(text):
    text = stray.sub("\n", text, count=1)
    print("bulk: stray method removed")

if "if hasattr(" in text:
    text = re.sub(
        r"running = await svc\.repo\.fetch_running_batch\(.*?else None",
        'running = await svc.repo.fetch_running_batch(user["user_id"])',
        text,
        count=1,
        flags=re.S,
    )
    print("bulk: hasattr guard removed")

if "engine_batch._keyboard()" in text:
    text = text.replace("engine_batch._keyboard()", "engine_batch.running_keyboard()")
    print("bulk: keyboard call renamed")

bulk.write_text(text, encoding="utf-8")

if "Any" not in text.replace("from typing import Any", ""):
    bulk.write_text(
        bulk.read_text(encoding="utf-8").replace("from typing import Any\n", "", 1),
        encoding="utf-8",
    )
    print("bulk: unused typing import dropped")

batch = pathlib.Path("peradox/engine/batch.py")
btext = batch.read_text(encoding="utf-8")
btext = btext.replace("def _keyboard()", "def running_keyboard()").replace(
    "reply_markup=_keyboard()", "reply_markup=running_keyboard()"
)
batch.write_text(btext, encoding="utf-8")
print("engine: keyboard renamed")

init = pathlib.Path("peradox/engine/__init__.py")
itext = init.read_text(encoding="utf-8")
if "running_keyboard" not in itext:
    itext = itext.replace(
        "from peradox.engine.batch import cancel, resume_all, start",
        "from peradox.engine.batch import cancel, resume_all, running_keyboard, start",
    ).replace('    "resume_all",', '    "resume_all",\n    "running_keyboard",')
    init.write_text(itext, encoding="utf-8")
    print("engine: export added")
