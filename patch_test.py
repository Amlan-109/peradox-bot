p = "tests/test_locales.py"
t = open(p, newline="").read()
assert t.count("== 76") == 2
open(p, "w", newline="").write(t.replace("== 76", "== 81"))
print("patched")