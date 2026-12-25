import subprocess
PROXY = "gw.tprx.io:8080"
AUTH = "k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
UA = "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

def run(label, args):
    r = subprocess.run(["curl.exe", "-s", "-L", "-c", "D:/Peradox/c.txt", "-b", "D:/Peradox/c.txt",
                        "-o", "-", "-w", "\nHTTP %{http_code} len=%{size_download} url=%{url_effective}\n",
                        *args], capture_output=True, text=True, timeout=40)
    print(f"--- {label} ---")
    print(r.stdout[:300].replace("\n", " "))
    print(r.stdout[-150:])

run("curl -L PROXY www.facebook.com/login", ["-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", UA, "https://www.facebook.com/login"])
run("curl -L PROXY www identify GET", ["-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", UA, "https://www.facebook.com/login/identify/?ctx=recover"])
run("curl -L PROXY www identify POST", ["-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", UA,
    "-d", "ctx=recover&email=%2B22370123456&did_submit=Search",
    "https://www.facebook.com/login/identify/?ctx=recover"])