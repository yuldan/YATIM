#!/usr/bin/env python3
"""
yatim-nday.py v1 — n-day hunter 2025-2026 (tech fingerprint -> check-only probe).
Pola: GET jinak berpasangan, vuln iff status flip / marker muncul. Zero state change:
tanpa shell, tanpa tulis ke target, tanpa creds. Yang butuh auth/RCE = guidance + tool.

Usage:
  python yatim-nday.py --help
  python yatim-nday.py selftest
  python yatim-nday.py tech --url https://example.com
  python yatim-nday.py list
  python yatim-nday.py probe --url https://example.com --path /admin
  python yatim-nday.py probe --url https://example.com --json
Deps: requests + urllib3.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
import urllib.parse as up
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import requests
    import urllib3
    urllib3.disable_warnings()
except ImportError:
    print("ERROR: pip install requests urllib3", file=sys.stderr)
    sys.exit(1)

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
OUT_BASE = ROOT / "_nday"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"

# tech: (nama, header-substr, body-substr, extra-url)
TECH = [
    ("Next.js", "x-powered-by: next.js", "__next", ""),
    ("Langflow", "", "/api/v1/flows", "/api/v1/flows"),
    ("WordPress", "", "wp-content", "/wp-json/"),
    ("Ivanti Connect", "dana-na", "/dana/", ""),
    ("PAN-OS GP", "", "global-protect", "/global-protect/login.esp"),
    ("FortiWeb", "fortiweb", "fortiweb", ""),
    ("React SPA", "", "static/js/main", ""),
    ("LiteSpeed", "server: litespeed", "", ""),
    ("Kentico", "", "kentico", ""),
    ("Sitecore", "", "sitecore", "/sitecore/"),
    ("Metabase", "", "metabase", "/api/session"),
    ("n8n", "", "n8n", "/signin"),
    ("Grafana", "", "grafana", "/login"),
    ("Joomla", "", "joomla", ""),
    ("Drupal", "x-drupal", "drupal", ""),
    ("Tomcat", "server: apache-coyote", "", "/manager/html"),
    ("SharePoint", "sharepoint", "sharepoint", ""),
    ("Exchange", "server: microsoft-iis", "owa", "/owa/"),
    ("Zimbra", "", "zimbra", ""),
    ("Roundcube", "", "roundcube", ""),
]

# nday: id, product, ringkas, severity, tech-match, safe-check
NDAY = [
    ("CVE-2025-29927", "Next.js middleware auth bypass", "Critical", "Next.js", "pair"),
    ("CVE-2025-55182", "React2Shell RCE", "Critical", "React SPA", "hint"),
    ("CVE-2025-3248", "Langflow RCE / missing auth", "Critical", "Langflow", "apiauth"),
    ("CVE-2025-0108", "PAN-OS auth bypass", "Critical", "PAN-OS GP", "hint"),
    ("CVE-2025-0282", "Ivanti stack overflow", "Critical", "Ivanti Connect", "hint"),
    ("CVE-2024-21887", "Ivanti command injection", "Critical", "Ivanti Connect", "hint"),
    ("CVE-2024-3400", "PAN-OS command injection", "Critical", "PAN-OS GP", "hint"),
    ("CVE-2024-40711", "Veeam RCE", "Critical", "Veeam", "hint"),
    ("CVE-2024-1709", "ScreenConnect auth bypass", "Critical", "ScreenConnect", "hint"),
    ("CVE-2025-24813", "Tomcat RCE", "High", "Tomcat", "hint"),
    ("CVE-2025-25257", "FortiWeb SQLi", "High", "FortiWeb", "hint"),
    ("CVE-2025-2746", "Kentico XSS", "Medium", "Kentico", "hint"),
    ("CVE-2025-53690", "Sitecore RCE", "Critical", "Sitecore", "hint"),
    ("CVE-2026-0770", "Langflow IDOR/RCE", "High", "Langflow", "apiauth"),
    ("CVE-2026-55255", "Langflow IDOR", "Medium", "Langflow", "apiauth"),
    ("CVE-2026-63030", "WP2Shell RCE", "Critical", "WordPress", "version"),
    ("CVE-2026-60137", "WP core SQLi", "High", "WordPress", "version"),
    ("CVE-2026-60004", "Gitea RCE", "High", "Gitea", "hint"),
    ("CVE-2026-64849", "MLflow SSRF", "High", "MLflow", "hint"),
    ("CVE-2026-77070", "n8n NoSQLi", "High", "n8n", "hint"),
    ("CVE-2026-21858", "n8n RCE", "Critical", "n8n", "hint"),
    ("CVE-2026-74979", "JimUReport auth bypass", "High", "JimUReport", "hint"),
    ("CVE-2026-41940", "cPanel auth bypass", "High", "cPanel", "hint"),
    ("CVE-2026-32202", "NTLMv2 LNK coercion", "Medium", "SMB-coerce", "hint"),
]

NX_BYPASS = {"X-Middleware-Subrequest": "src/middleware:nowaf:1:1:pages/_middleware"}


def log(m):
    print(f"[nday] {m}", flush=True)


def rel(p) -> str:
    try:
        return Path(p).relative_to(ROOT).as_posix()
    except Exception:
        return Path(p).name


def slug(u: str) -> str:
    h = up.urlparse(u).netloc if "://" in u else u.split("/")[0]
    return re.sub(r"[^\w.-]", "_", h)[:60] or "target"


def fetch(sess, url, headers=None, timeout=12):
    try:
        r = sess.get(url, headers=headers or {}, timeout=timeout, allow_redirects=False)
        return r.status_code, dict(r.headers), r.text[:8000]
    except Exception as e:
        return 0, {}, str(e)[:200]


def detect_tech(base: str, sess, timeout: int) -> List[Dict]:
    code, hdrs, body = fetch(sess, base, {"User-Agent": UA}, timeout)
    hl = {str(k).lower(): str(v).lower() for k, v in hdrs.items()}
    low = body.lower()
    found = []
    for name, hs, bs, extra in TECH:
        sigs = []
        if hs and any(hs in f"{k}: {v}" for k, v in hl.items()):
            sigs.append(f"hdr:{hs}")
        if bs and bs.lower() in low:
            sigs.append("body")
        if extra:
            c2, _, b2 = fetch(sess, base.rstrip("/") + extra, {"User-Agent": UA}, timeout)
            if c2 in (200, 401, 403) and ("not found" not in b2.lower()[:300] or c2 == 200):
                sigs.append(f"path:{extra}")
        if sigs:
            found.append({"tech": name, "signals": sigs})
    # version disclose (safe): WP readme + generator meta
    m = re.search(r'name="generator" content="WordPress ([0-9.]+)', body, re.I)
    if m:
        found.append({"tech": "WordPress", "signals": [f"version:{m.group(1)}"]})
    return found


def check_nextjs(sess, base: str, path: str, timeout: int) -> Dict:
    """CVE-2025-29927 check-only: GET pair, vuln iff non-2xx -> 2xx flip."""
    url = base.rstrip("/") + (path or "/")
    c0, _, _ = fetch(sess, url, {"User-Agent": UA}, timeout)
    h = dict(NX_BYPASS)
    h["User-Agent"] = UA
    c1, _, _ = fetch(sess, url, h, timeout)
    vuln = c0 not in (200, 201, 204, 301, 302, 304, 307, 308) and c1 in (200, 201, 204)
    return {"id": "CVE-2025-29927", "confidence": "CONFIRMED" if vuln else "not-vuln",
            "evidence": f"{url} {c0}->{c1} via X-Middleware-Subrequest",
            "severity": "Critical" if vuln else "Info"}


def check_langflow_auth(sess, base: str, timeout: int) -> Dict:
    c, _, b = fetch(sess, base.rstrip("/") + "/api/v1/flows", {"User-Agent": UA}, timeout)
    exposed = c == 200 and ("flows" in b.lower() or "id" in b.lower()[:500])
    return {"id": "CVE-2025-3248-missing-auth", "confidence": "CONFIRMED" if exposed else "not-vuln",
            "evidence": f"GET /api/v1/flows -> {c} (tanpa auth)",
            "severity": "Critical" if exposed else "Info"}


def cmd_tech(a) -> int:
    base = a.url if "://" in a.url else "https://" + a.url
    if getattr(a, "dry", False):
        print(f"[DRY] tech {base}")
        return 0
    sess = requests.Session()
    sess.verify = False
    found = detect_tech(base, sess, a.timeout)
    if getattr(a, "json", False):
        print(json.dumps({"target": base, "tech": found}, indent=2))
    else:
        print(f"TECH {base}: {len(found)} terdeteksi")
        for f in found:
            print(f"  - {f['tech']:14} {','.join(f['signals'][:3])}")
    return 0


def cmd_list(a) -> int:
    print(f"NDAY DB ({len(NDAY)} entri 2024-2026, check-only aman):")
    for nid, what, sev, tech, how in NDAY:
        print(f"  {nid:16} [{sev:8}] {tech:14} {what[:52]} ({how})")
    return 0


def cmd_probe(a) -> int:
    base = a.url if "://" in a.url else "https://" + a.url
    host = slug(base)
    outdir = OUT_BASE / host
    outdir.mkdir(parents=True, exist_ok=True)
    if getattr(a, "dry", False):
        print(f"[DRY] probe {base} (tech + safe-checks)")
        return 0
    sess = requests.Session()
    sess.verify = False
    tech = detect_tech(base, sess, a.timeout)
    names = {t["tech"] for t in tech}
    findings = []
    if "Next.js" in names:
        for p in ([a.path] if getattr(a, "path", "") else ["/admin", "/dashboard"]):
            r = check_nextjs(sess, base, p, a.timeout)
            if r["confidence"] == "CONFIRMED":
                findings.append(r)
                break
    if "Langflow" in names:
        r = check_langflow_auth(sess, base, a.timeout)
        if r["confidence"] == "CONFIRMED":
            findings.append(r)
    hints = [dict(zip(("id", "what", "severity", "tech", "how"), n))
             for n in NDAY if n[3] in names and n[4] == "hint"]
    (outdir / "nday.json").write_text(json.dumps(
        {"target": base, "ts": datetime.now().isoformat(timespec="seconds"),
         "tech": tech, "confirmed": findings, "hints": hints[:12]}, indent=2), encoding="utf-8")
    md = [f"# n-day {base}", f"- tech: {', '.join(sorted(names)) or '-'}",
          f"- confirmed: {len(findings)}", ""]
    for f in findings:
        md += [f"## {f['id']} [{f['severity']}]", f"- {f['evidence']}", ""]
    if hints:
        md.append("## Hints (butuh nuclei/auth, bukan check-only):")
        md += [f"- {h['id']} [{h['severity']}] {h['what'][:60]}" for h in hints[:12]]
    (outdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    if getattr(a, "json", False):
        print(json.dumps({"target": base, "confirmed": findings,
                          "hints": [h["id"] for h in hints[:12]]}, indent=2))
    else:
        print(f"DONE confirmed={len(findings)} hints={len(hints)} -> {rel(outdir)}/report.md")
        for f in findings:
            print(f" - {f['id']} {f['confidence']}")
    return 0


def cmd_selftest(a) -> int:
    rows, ok = [], True
    try:
        assert slug("https://x/y") == "x" and rel(OUT_BASE / "h" / "f") == "_nday/h/f"
        rows.append(["slug+rel", "PASS"])
    except Exception:
        rows.append(["slug+rel", "FAIL"]); ok = False
    try:
        assert len(NDAY) >= 20 and all(len(n) == 5 for n in NDAY)
        rows.append(["db-shape", "PASS"])
    except Exception:
        rows.append(["db-shape", "FAIL"]); ok = False
    try:
        techs = {n[3] for n in NDAY}
        assert {"Next.js", "Langflow", "WordPress"} <= techs
        rows.append(["db-coverage", "PASS"])
    except Exception:
        rows.append(["db-coverage", "FAIL"]); ok = False
    print("-- selftest nday (no network) --")
    for r in rows:
        print(f"  [{r[1]:4}] {r[0]}")
    print("OVERALL: PASS" if ok else "OVERALL: FAIL")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim-nday.py", description="n-day hunter 2025-2026 check-only v1")
    p.add_argument("--timeout", type=int, default=12)
    p.add_argument("--dry", action="store_true")
    p.add_argument("--json", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("selftest", help="unit tanpa network")
    s.set_defaults(fn=cmd_selftest)
    s = sub.add_parser("tech", help="fingerprint teknologi")
    s.add_argument("--url", required=True)
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_tech)
    s = sub.add_parser("list", help="DB n-day 2024-2026")
    s.set_defaults(fn=cmd_list)
    s = sub.add_parser("probe", help="safe-check diferensial + hints")
    s.add_argument("--url", required=True)
    s.add_argument("--path", default="")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_probe)
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print(f"fatal: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
