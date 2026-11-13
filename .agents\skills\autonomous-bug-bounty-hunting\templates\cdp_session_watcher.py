#!/usr/bin/env python3
"""CDP session watcher for anti-bot targets (DataDome/Cloudflare class).

Launch real Chrome headed with a dedicated profile + --remote-debugging-port,
run this script in background, ask the user for the ONE human gesture, and it
records auth-purpose HAR to a JSONL file, polls cookies every 5s, and stops as
soon as the session probe returns 200 -> cookies saved to secrets/.

Worked 2026-08-09 on Etsy (see references/anti-bot-human-gesture-watcher.md).
"""
import json, time, urllib.request
from pathlib import Path
from websocket import create_connection

PORT = 9223  # match --remote-debugging-port
BASE = Path("D:/[REDACTED]/reverse engenering/hermes")  # adjust
TARGET_DIR = BASE / "bugbounty_etsy"                                 # adjust
EV = TARGET_DIR / "evidence"; (EV / "manual_har").mkdir(parents=True, exist_ok=True)
LOG = EV / "manual_har" / "events.jsonl"
COOKIES = TARGET_DIR / "secrets" / "cookies_A_fresh.json"
PROBE_PATH = "/api/v3/ajax/member"  # returns 200 when logged in
MATCH = ["signin", "register", "join", "member", "neu", "captcha", "account", "login"]
LOG.write_text("", encoding="utf-8")

def pick():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=10) as r:
        tabs = json.loads(r.read().decode())
    return [t for t in tabs if t.get("type") == "page"][0]["webSocketDebuggerUrl"]

def main():
    c = create_connection(pick(), timeout=60)
    mid = [0]
    def send(method, params=None):
        mid[0] += 1
        c.send(json.dumps({"id": mid[0], "method": method, "params": params or {}}))
        while True:
            m = json.loads(c.recv())
            if m.get("id") == mid[0]:
                return m
    send("Runtime.enable"); send("Network.enable")
    print("WATCHING. User: do the human register/login in Chrome.", flush=True)
    start = time.time()
    while time.time() - start < 600:
        try:
            m = json.loads(c.recv())
            if m.get("method") in ("Network.responseReceived", "Network.requestWillBeSent", "Network.loadingFailed"):
                p = m["params"]
                u = p.get("response", {}).get("url", "") if m["method"] == "Network.responseReceived" else p.get("request", {}).get("url", "")
                if any(k in u for k in MATCHES):
                    rec = {"t": time.time(), "m": m["method"], "url": u[:300]}
                    if m["method"] == "Network.responseReceived":
                        rec["status"] = p["response"].get("status")
                        rec["mime"] = p["response"].get("mimeType", "")
                    with LOG.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(rec) + "\n")
                    print("REC", rec.get("status", ""), u[:110], flush=True)
        except Exception:
            pass
        now = int(time.time() - start)
        if now % 5 == 0:
            try:
                ck = send("Network.getAllCookies")
                et = [x for x in ck.get("result", {}).get("cookies", []) if ".etsy.com" in (x.get("domain") or "")]
                if et:
                    COOKIES.write_text(json.dumps(et, indent=2), encoding="utf-8")
                mem = send("Runtime.evaluate", {"expression": f"fetch('{PROBE_TEXT}',{{credentials:'include'}}).then(r=>r.status).catch(e=>'ERR')", "awaitPromise": True, "returnByValue": True})
                mst = mem.get("result", {}).get("result", {}).get("value")
                print(f"t+{now}s member={mst} cookies={len(et)}", flush=True)
                if mst == 200:
                    print("LOGIN_OK cookies saved", flush=True)
                    break
            except Exception:
                pass
    c.close()
    print("DONE")

if __name__ == "__main__":
    main()