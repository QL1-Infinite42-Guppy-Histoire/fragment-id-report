#!/usr/bin/env python3
import concurrent.futures
import http.client
import json
import os
import string
import time
import urllib.error
import urllib.request

URL = "https://namesniper.pro/mcp"
OUT = "/tmp/namesniper_repdigits_raw.json"
NAMES = [c * n for n in range(4, 11) for c in string.ascii_lowercase]

def fetch(name):
    payload = {
        "jsonrpc": "2.0",
        "id": name,
        "method": "tools/call",
        "params": {
            "name": "namesniper_telegram_price",
            "arguments": {"username": name},
        },
    }
    last_error = None
    for attempt in range(8):
        try:
            req = urllib.request.Request(
                URL,
                data=json.dumps(payload).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                    "User-Agent": "Mozilla/5.0 (compatible; fragment-id-report/1.0)",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as r:
                    status = r.status
                    raw = r.read()
            except http.client.IncompleteRead as e:
                status = 200
                raw = e.partial or b""
            text = raw.decode("utf-8", "replace")
            if status == 429:
                raise RuntimeError("HTTP 429 rate limited: " + text[:500])
            lines = [x[6:] for x in text.splitlines() if x.startswith("data: ")]
            if not lines:
                raise RuntimeError(f"no SSE data, status={status}: {text[:500]}")
            obj = json.loads(lines[-1])
            if "error" in obj:
                raise RuntimeError("JSON-RPC error: " + json.dumps(obj["error"])[:500])
            content = obj["result"]["content"][0]["text"]
            data = json.loads(content)
            data["_fetched_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            return name, data, None
        except Exception as e:  # retry transient network / rate errors
            last_error = f"{type(e).__name__}: {e}"
            # Hard stop signal is handled by caller if repeated 429s.
            time.sleep(min(30, 2 ** attempt))
    return name, None, last_error

def main():
    cache = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            cache = json.load(f)
    todo = [n for n in NAMES if n not in cache or cache[n].get("_error")]
    print(f"total={len(NAMES)} cached={len(NAMES)-len(todo)} todo={len(todo)}", flush=True)
    errors = {}
    done = 0
    # Modest concurrency for a free unauthenticated API.
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        futures = {ex.submit(fetch, n): n for n in todo}
        for fut in concurrent.futures.as_completed(futures):
            name, data, err = fut.result()
            done += 1
            if data is not None:
                cache[name] = data
            else:
                errors[name] = err
                cache[name] = {"username": name, "_error": err}
            if done % 10 == 0 or done == len(todo):
                with open(OUT, "w", encoding="utf-8") as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2, sort_keys=True)
                print(f"done={done}/{len(todo)} errors={len(errors)}", flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2, sort_keys=True)
    print(json.dumps({"saved": OUT, "records": len(cache), "errors": errors}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
