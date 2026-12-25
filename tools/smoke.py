import importlib
import traceback

MODULES = [
    "peradox.config",
    "peradox.db.database",
    "peradox.db.repository",
    "peradox.services.proxy_check",
    "peradox.engine.geo",
    "peradox.engine.normalize",
    "peradox.engine.pool",
    "peradox.engine.trigger",
    "peradox.engine.playwright_worker",
    "peradox.engine.batch",
    "peradox.engine",
    "peradox.handlers.bulk",
    "main",
]

failing = 0
for name in MODULES:
    try:
        importlib.import_module(name)
        print("ok  ", name)
    except Exception:
        failing += 1
        print("FAIL", name)
        traceback.print_exc(limit=2)

print(f"\n{failing} failing")
