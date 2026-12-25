p = "peradox/engine/pool.py"
t = open(p, newline="").read()
old = "self.bucket = Bucket(rate_per_slot)"
new = ("# One number burns 2-3 tokens (identify + initiate sms + whatsapp).\n"
       "        # Scale so rate_per_slot is numbers/min, not requests/min.\n"
       "        self.bucket = Bucket(rate_per_slot * 3, burst=3)")
assert t.count(old) == 1, t.count(old)
open(p, "w", newline="").write(t.replace(old, new))
print("patched")