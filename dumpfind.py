#!/usr/bin/env python3
"""
dumpfind.py - YATIM DUMP / LEAK DISCOVERY ENGINE
======================================================
Autonomous search across paste sites, code hosts, search engines, open
directories and Tor indexes for leaked card data, credentials and PII.

Modes:
  paste     - search paste sites (Pastebin/Pastie/Rentry/dpaste/Hastebin)
  github    - search code hosts (GitHub API: code/repos/gists)
  dork      - search engines via dork queries
  dirs      - hunt open directories / exposed dumps
  onion     - search Tor indexes (Ahmia) [requires network to .onion gateway]
  all       - run every source
  extract   - run extractors on a local file/dir (no network)

Usage:
  python dumpfind.py all --query "visa dump" --out ./_dump
  python dumpfind.py paste --query "credit card" 
  python dumpfind.py github --query "cardnumber cvv" --token <GH_TOKEN>
  python dumpfind.py dork --query "filetype:sql inurl:dump"
  python dumpfind.py extract --file dump.txt
  python dumpfind.py onion --query "cc dump"

Dependencies:
  pip install requests urllib3
Optional:
  pip install googlesearch-python   (dork backend fallback)
  pip install torpy                (true .onion requests)
"""

import argparse
import base64
import concurrent.futures as cf
import json
import os
import re
import sys
import time
import urllib.parse as up
from datetime import datetime
from pathlib import Path

try:
    import requests
    import urllib3
    urllib3.disable_warnings()
except ImportError:
    print("ERROR: pip install requests urllib3")
    sys.exit(1)

ROOT = Path(__file__).parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TIMEOUT = 15

# ============================================================
# SOURCE DEFINITIONS
# ============================================================
PASTE_SOURCES = [
    ("pastebin_search", "https://pastebin.com/search?q={q}"),
    ("dpaste_search", "https://dpaste.org/search/?q={q}"),
    ("rentry", "https://rentry.co/{q}"),
    ("hastebin", "https://hastebin.com/documents/{q}"),
    ("controlc_search", "https://controlc.com/index.php?act=search&q={q}"),
    ("paste_ee_search", "https://paste.ee/search?q={q}"),
    ("ghostbin", "https://ghostbin.com/search?q={q}"),
    ("ideone", "https://ideone.com/recent"),
]

PASTE_API = [
    ("pastebin_raw", "https://pastebin.com/raw/{id}"),
    ("hastebin_raw", "https://hastebin.com/raw/{id}"),
    ("dpaste_raw", "https://dpaste.org/{id}/raw"),
]

DORK_ENGINES = [
    ("google", "https://www.google.com/search?q={q}&num=30"),
    ("bing", "https://www.bing.com/search?q={q}&count=30"),
    ("duckduckgo", "https://html.duckduckgo.com/html/?q={q}"),
    ("yandex", "https://yandex.com/search/?text={q}"),
    ("startpage", "https://www.startpage.com/sp/search?query={q}"),
]

# Prebuilt dork templates for common leak discovery
DORK_TEMPLATES = [
    'filetype:sql "INSERT INTO" "credit_card"',
    'filetype:sql "card_number" "cvv"',
    'filetype:csv "cardnumber" "cvv"',
    'filetype:txt "cc_number" "exp"',
    'filetype:env "STRIPE_SECRET"',
    'filetype:env "AWS_SECRET_ACCESS_KEY"',
    'filetype:log "password=" ',
    'filetype:xls "cvv" "card number"',
    'intitle:"index of" "dump.sql"',
    'intitle:"index of" "backup" "sql"',
    'inurl:dump.php',
    '"-----BEGIN RSA PRIVATE KEY-----"',
    '"-----BEGIN OPENSSH PRIVATE KEY-----"',
    'site:pastebin.com "cvv" "exp"',
    'site:ghostbin.com "card"',
]

ONION_INDEX = [
    ("ahmia", "https://ahmia.fi/search/?q={q}"),
    ("torch", "http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion/search?query={q}"),
    ("darksearch", "https://darksearch.io/api/search?query={q}"),
]

# ============================================================
# EXTRACTORS
# ============================================================
PAN_RE = re.compile(r"(?<!\d)((?:\d[ -|]?){12,18}\d)(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
CRED_RE = re.compile(r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})[:|;,\s]+(\S{4,})")
PHONE_RE = re.compile(r"(?<!\d)(\+?\d{1,3}[\s\-.]?)?(\(?\d{2,4}\)?[\s\-.]?)\d{3,4}[\s\-.]?\d{3,4}(?!\d)")
NIK_RE = re.compile(r"(?<!\d)\d{16}(?!\d)")             # Indonesian NIK
SSN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")   # US SSN
IP_RE = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")

SECRET_PATTERNS = {
    "aws_key": r"AKIA[0-9A-Z]{16}",
    "aws_secret": r"(?i)aws_secret_access_key\s*[:=]\s*([A-Za-z0-9/+=]{40})",
    "stripe_live": r"sk_live_[A-Za-z0-9]{20,}",
    "stripe_test": r"sk_test_[A-Za-z0-9]{20,}",
    "github_token": r"ghp_[A-Za-z0-9]{36}",
    "google_api": r"AIza[0-9A-Za-z\-_]{35}",
    "slack_token": r"xox[baprs]-[A-Za-z0-9\-]{10,}",
    "private_key": r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----",
    "jwt": r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "generic_secret": r"(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*[\"']?([A-Za-z0-9_\-]{12,})",
}

CC_CONTEXT = ["card", "cc", "pan", "credit", "debit", "visa", "mastercard",
              "amex", "cvv", "cvc", "expir", "exp_date", "billing", "cardholder"]


def luhn_ok(n: str) -> bool:
    d = [int(x) for x in n if x.isdigit()]
    if len(d) < 12:
        return False
    t = 0
    for i, x in enumerate(reversed(d)):
        if i % 2:
            x *= 2
            if x > 9:
                x -= 9
        t += x
    return t % 10 == 0


def brand(pan):
    if pan.startswith("4"):
        return "Visa"
    if pan[:2] in ("51", "52", "53", "54", "55"):
        return "Mastercard"
    if pan[:2] in ("34", "37"):
        return "Amex"
    if pan[:4] == "6011" or pan[:2] == "65":
        return "Discover"
    if pan[:2] == "35":
        return "JCB"
    if pan[:2] == "62":
        return "UnionPay"
    return "Unknown"


def extract_cc(text, source):
    out, seen = [], set()
    low = text.lower()
    for m in PAN_RE.finditer(text):
        pan = re.sub(r"\D", "", m.group(1))
        if not (13 <= len(pan) <= 19) or not luhn_ok(pan):
            continue
        if pan in seen:
            continue
        seen.add(pan)
        win = text[max(0, m.start()-120):m.end()+160]
        conf = sum(1 for k in CC_CONTEXT if k in win.lower())
        exp = cvv = None
        me = re.search(r"(exp\w*|valid\w*)[^\d]{0,20}(\d{2})[/\-. ]?(\d{2,4})", win.lower())
        if me:
            exp = f"{me.group(2)}/{me.group(3)}"
        mc = re.search(r"(cvv|cvc|csc)[^\d]{0,12}(\d{3,4})", win.lower())
        if mc:
            cvv = mc.group(2)
        out.append({"type": "cc", "pan": pan, "brand": brand(pan),
                    "exp": exp, "cvv": cvv,
                    "confidence": "high" if conf >= 2 else ("medium" if conf else "low"),
                    "source": source})
    return out


def extract_creds(text, source):
    out, seen = [], set()
    for m in CRED_RE.finditer(text):
        email, pw = m.group(1), m.group(2)
        key = email.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"type": "cred", "email": email, "password": pw, "source": source})
    return out


def extract_pii(text, source):
    out = []
    for e in set(EMAIL_RE.findall(text)):
        out.append({"type": "pii_email", "value": e, "source": source})
    for n in set(NIK_RE.findall(text)):
        out.append({"type": "pii_nik", "value": n, "source": source})
    for s in set(SSN_RE.findall(text)):
        out.append({"type": "pii_ssn", "value": s, "source": source})
    return out


def extract_secrets(text, source):
    out = []
    for name, pat in SECRET_PATTERNS.items():
        for m in re.findall(pat, text):
            val = m if isinstance(m, str) else (m[0] if m else "")
            if val:
                out.append({"type": "secret", "kind": name,
                            "value": val[:60], "source": source})
    return out


def extract_all(text, source):
    return (extract_cc(text, source) + extract_creds(text, source) +
            extract_pii(text, source) + extract_secrets(text, source))


# ============================================================
# HTTP
# ============================================================
def get(url, headers=None, tor=False, timeout=TIMEOUT):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    try:
        if tor:
            proxies = {"http": "socks5h://127.0.0.1:9050",
                       "https": "socks5h://127.0.0.1:9050"}
            return requests.get(url, headers=h, proxies=proxies, timeout=timeout, verify=False)
        return requests.get(url, headers=h, timeout=timeout, verify=False)
    except requests.RequestException:
        return None


# ============================================================
# SOURCES
# ============================================================
def src_paste(query, results):
    for name, tpl in PASTE_SOURCES:
        url = tpl.format(q=up.quote(query))
        r = get(url)
        if r and r.status_code == 200 and len(r.text) > 200:
            hits = extract_all(r.text, f"{name}:{url}")
            if hits:
                results.extend(hits)
                print(f"  [+] {name}: {len(hits)} hits")


def src_github(query, results, token=None):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    endpoints = [
        f"https://api.github.com/search/code?q={up.quote(query)}&per_page=30",
        f"https://api.github.com/search/repositories?q={up.quote(query)}&per_page=20",
        f"https://api.github.com/search/gists?q={up.quote(query)}&per_page=20",
    ]
    for ep in endpoints:
        r = get(ep, headers=headers)
        if not r or r.status_code != 200:
            continue
        try:
            items = r.json().get("items", [])
        except Exception:
            continue
        for it in items[:30]:
            # pull raw content where possible
            raw = it.get("html_url") or it.get("url")
            if it.get("url") and "gists" in it.get("url", ""):
                g = get(it["url"], headers=headers)
                if g and g.status_code == 200:
                    txt = json.dumps(g.json())
                    results.extend(extract_all(txt, f"github_gist:{raw}"))
                    print(f"  [+] gist {raw}: {len(extract_all(txt, raw))} hits")
            # record path/description context
            ctx = json.dumps(it)
            hits = extract_all(ctx, f"github:{raw}")
            if hits:
                results.extend(hits)


def src_dork(query, results, extra=True):
    queries = [query] + (DORK_TEMPLATES if extra else [])
    for eng, tpl in DORK_ENGINES:
        for q in queries:
            url = tpl.format(q=up.quote(q))
            r = get(url)
            if not r or r.status_code != 200:
                continue
            links = re.findall(r'https?://[^\s"\'<>]+', r.text)
            # fetch a sample of interesting results
            cand = [l for l in links if any(k in l.lower() for k in
                    ("paste", "dump", ".sql", ".csv", ".txt", ".env", "raw", "gist"))][:8]
            for c in cand:
                rr = get(c)
                if rr and rr.status_code == 200:
                    hits = extract_all(rr.text, f"{eng}:{c}")
                    if hits:
                        results.extend(hits)
                        print(f"  [+] {eng} {c[:60]}: {len(hits)} hits")
            time.sleep(0.6)


def src_dirs(query, results):
    # open directory hunt
    dorks = [
        'intitle:"index of" dump.sql',
        'intitle:"index of" "backup"',
        'intitle:"index of" "cards"',
        'intitle:"index of" "cc" '.strip(),
    ]
    for d in dorks:
        url = f"https://html.duckduckgo.com/html/?q={up.quote(d)}"
        r = get(url)
        if not r:
            continue
        for link in re.findall(r'https?://[^\s"\'<>]+', r.text)[:10]:
            rr = get(link)
            if rr and rr.status_code == 200 and ("Index of /" in rr.text or "Parent Directory" in rr.text):
                hits = extract_all(rr.text, f"dir:{link}")
                if hits:
                    results.extend(hits)
                    print(f"  [+] dir {link[:60]}: {len(hits)} hits")


def src_onion(query, results, tor=False):
    for name, tpl in ONION_INDEX:
        url = tpl.format(q=up.quote(query))
        r = get(url, tor=tor or urlparse_onion(url))
        if r and r.status_code == 200:
            hits = extract_all(r.text, f"{name}:{url}")
            if hits:
                results.extend(hits)
                print(f"  [+] {name}: {len(hits)} hits")
            # surface result links
            for link in re.findall(r'https?://[^\s"\'<>]+', r.text)[:10]:
                if link.endswith(".onion") or "onion" in link:
                    print(f"      .onion -> {link[:80]}")


def urlparse_onion(url):
    return ".onion" in url


# ============================================================
# DRIVER
# ============================================================
def dedupe(results):
    seen, out = set(), []
    for r in results:
        k = json.dumps(r, sort_keys=True)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def save(outdir, results, query):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    by_type = {}
    for r in results:
        by_type.setdefault(r["type"], []).append(r)
    (outdir / "dump_all.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for t, items in by_type.items():
        (outdir / f"dump_{t}.txt").write_text(
            "\n".join(json.dumps(i) for i in items), encoding="utf-8")

    lines = [f"# Dump Discovery Report", f"Query: {query}",
             f"Generated: {datetime.now().isoformat(timespec='seconds')}", ""]
    lines.append("## Summary")
    for t, items in sorted(by_type.items()):
        lines.append(f"- {t}: **{len(items)}**")
    lines.append("")
    cc = by_type.get("cc", [])
    if cc:
        lines.append("## Card data")
        lines.append("| PAN | Brand | Exp | CVV | Conf | Source |")
        lines.append("|-----|-------|-----|-----|------|--------|")
        for c in cc[:200]:
            lines.append(f"| {c['pan']} | {c['brand']} | {c.get('exp') or '-'} | "
                         f"{c.get('cvv') or '-'} | {c.get('confidence')} | {c['source'][:40]} |")
        lines.append("")
    creds = by_type.get("cred", [])
    if creds:
        lines.append("## Credentials")
        for c in creds[:200]:
            lines.append(f"- {c['email']}:{c['password']}  ({c['source'][:40]})")
        lines.append("")
    (outdir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[+] saved -> {outdir}  (all={len(results)})")


def run_sources(args, results):
    if args.mode in ("paste", "all"):
        print("[*] paste sites"); src_paste(args.query, results)
    if args.mode in ("github", "all"):
        print("[*] code hosts"); src_github(args.query, results, token=args.token)
    if args.mode in ("dork", "all"):
        print("[*] search engines"); src_dork(args.query, results, extra=not args.no_extra_dorks)
    if args.mode in ("dirs", "all"):
        print("[*] open directories"); src_dirs(args.query, results)
    if args.mode in ("onion", "all"):
        print("[*] tor indexes"); src_onion(args.query, results, tor=args.tor)


def main():
    ap = argparse.ArgumentParser(description="Dump/leak discovery engine.")
    sub = ap.add_subparsers(dest="mode", required=True)

    for m in ("paste", "github", "dork", "dirs", "onion", "all"):
        p = sub.add_parser(m)
        p.add_argument("--query", "-q", required=True)
        p.add_argument("--out", default="./_dump")
        p.add_argument("--token", help="GitHub token (optional)")
        p.add_argument("--tor", action="store_true", help="Route through Tor (127.0.0.1:9050)")
        p.add_argument("--no-extra-dorks", action="store_true")

    p = sub.add_parser("extract")
    p.add_argument("--file", required=True)
    p.add_argument("--out", default="./_dump")

    args = ap.parse_args()

    if args.mode == "extract":
        text = Path(args.file).read_text(errors="ignore")
        res = dedupe(extract_all(text, f"file:{args.file}"))
        save(args.out, res, f"extract:{args.file}")
        return

    print(f"[*] dumpfind mode={args.mode} query='{args.query}'")
    results = []
    run_sources(args, results)
    results = dedupe(results)
    save(args.out, results, args.query)


if __name__ == "__main__":
    main()
