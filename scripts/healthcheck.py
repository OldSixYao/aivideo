from urllib.request import urlopen


with urlopen("http://127.0.0.1:17860/healthz", timeout=5) as response:
    if response.status != 200:
        raise SystemExit(f"health check failed: HTTP {response.status}")
print("ok")

