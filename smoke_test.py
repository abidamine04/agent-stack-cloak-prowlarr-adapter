import json
import os
import urllib.request

adapter_url = os.getenv(
    "ADAPTER_URL",
    "http://cloak-prowlarr-adapter:8191/v1",
)
target_url = os.getenv(
    "TARGET_URL",
    "https://prowlarr.servarr.com/v1/ping",
)

payload = json.dumps(
    {
        "cmd": "request.get",
        "url": target_url,
        "maxTimeout": 60000,
    }
).encode()

request = urllib.request.Request(
    adapter_url,
    data=payload,
    headers={"Content-Type": "application/json"},
    method="POST",
)

with urllib.request.urlopen(request, timeout=90) as response:
    result = json.load(response)

solution = result.get("solution", {})
print("STATUS:", result.get("status"))
print("HTTP:", solution.get("status"))
print("URL:", solution.get("url"))
print("HTML_BYTES:", len(solution.get("response", "").encode()))
print("COOKIES:", len(solution.get("cookies", [])))
