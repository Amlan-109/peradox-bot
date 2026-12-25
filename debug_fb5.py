import subprocess, sys
PROXY = "gw.tprx.io:8080"
AUTH = "k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
UA = "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

def run(label, args):
    r = subprocess.run(["curl.exe", "-s", "-o", "-", "-w", "\nHTTP %{http_code} len=%{size_download} ip=%{remote_ip} tls=%{ssl_version}\n", *args],
                       capture_output=True, text=True, timeout=40)
    body = r.stdout
    print(f"--- {label} ---")
    print(body[:200].replace("\n", " "))
    print(body[-120:])

run("curl DIRECT www.facebook.com/login", ["-A", UA, "https://www.facebook.com/login"])
run("curl DIRECT m.facebook.com/", ["-A", UA, "https://m.facebook.com/"])
run("curl PROXY www.facebook.com/login", ["-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", UA, "https://www.facebook.com/login"])
run("curl PROXY m.facebook.com/login/identify", ["-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", UA, "https://m.facebook.com/login/identify/?ctx=recover"])