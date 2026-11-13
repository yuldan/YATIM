#!/usr/bin/env python3
"""
yatim-criminal.py v1 — full-spectrum RED+BLACK+CRIMINAL orchestrator.

Bukan reimplementasi: SEMUA eksekusi delegasi subprocess ke ready tools
(tool-first). File ini = posture routing + job DAG + captcha routing +
evidence close. Metodologi penuh: .agents/skills/criminal-full/SKILL.md.
Blackhat reference: blackhat-mode (tidak diduplikat, di-routing).

Postures:
  red      = stealth chain (recon -> bypass -> pwn -> dump -> loot -> close)
  black    = value chain (recon -> hunt -> dump -> leak -> payment -> close)
  criminal = horizontal (recon -> bypass -> dump -> leak -> loot -> close + weapon hints)
  godmode  = everything sequential + zeroleak close

Usage:
  python yatim-criminal.py --help
  python yatim-criminal.py capability
  python yatim-criminal.py captcha --url https://t/login
  python yatim-criminal.py do "assessment web https://example.com" --dry
  python yatim-criminal.py run --target https://example.com --profile godmode --dry
  python yatim-criminal.py run --target example.com --profile red --stealth
  python yatim-criminal.py validate
Deps: stdlib only (subprocess ke tool ready).
"""
from __future__ import annotations
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
PY = sys.executable
SKILL_DIR = ROOT / ".agents" / "skills"

# tool -> file (must exist; checked in validate)
TOOLS = {
    "recon": "recon.py", "webhunt": "webhunt.py", "webpwn": "webpwn.py",
    "dbdump": "dbdump.py", "dbdumpx": "dbdumpx.py", "dumpfind": "dumpfind.py",
    "paytools": "paytools.py", "stripe3ds": "stripe3ds.py",
    "ratkit": "ratkit.py", "phishkit": "phishkit.py", "ransim": "ransim.py",
    "credharvest": "credharvest.py", "exfilkit": "exfilkit.py",
    "zeroleak": "zeroleak.py", "omni": "omni.py",
    "evasion": "yatim-evasion.py", "wafbypassx": "wafbypassx.py",
    "captcha_solver": "captcha_solver.py", "captcha_ocr": "captcha_ocr.py",
    "recaptcha_audio": "recaptcha_audio.py", "ocr_login": "ocr_login.py",
}

PROFILES = {
    "red": {"desc": "stealth adversary chain",
            "jobs": [("recon", "recon"), ("bypass", "wafbypassx"), ("pwn", "webpwn"),
                     ("dump", "dbdumpx"), ("loot", "credharvest"), ("close", "zeroleak")]},
    "black": {"desc": "access-to-value chain",
              "jobs": [("recon", "recon"), ("hunt", "webhunt"), ("dump", "dbdumpx"),
                       ("leak", "dumpfind"), ("payment", "paytools"), ("close", "zeroleak")]},
    "criminal": {"desc": "horizontal capability chain + weapon hints",
                 "jobs": [("recon", "recon"), ("bypass", "wafbypassx"), ("dump", "dbdumpx"),
                          ("leak", "dumpfind"), ("loot", "credharvest"), ("close", "zeroleak")]},
    "godmode": {"desc": "everything sequential + close",
                "jobs": [("recon", "recon"), ("bypass", "wafbypassx"), ("pwn", "webpwn"),
                         ("dump", "dbdumpx"), ("leak", "dumpfind"), ("loot", "credharvest"),
                         ("exfil", "exfilkit"), ("close", "zeroleak")]},
}

WEAPONS = {
    "ratkit": "managed agent builder — python ratkit.py --help",
    "phishkit": "credential-harvesting kit — python phishkit.py --help",
    "ransim": "file-encryption sim (IR exercise) — python ransim.py --help",
    "exfilkit": "exfil channel — python exfilkit.py --help",
    "omni": "full-chain 7-stage — python omni.py --target T --all --key K",
    "apex": "meta DAG — python yatim-apex.py run --target T --profile full",
}

def _ptable(headers, rows, title=""):
    try:
        cols = len(headers)
        data = [[str(c) for c in r] + [""] * (cols - len(r)) for r in rows]
        caps = [16, 22, 48][:cols] if cols == 3 else [16] * (cols - 1) + [48]
        cut = []
        for r in data:
            nr = []
            for i, c in enumerate(r):
                c = " ".join(c.split())
                if len(c) > caps[i]:
                    c = c[:caps[i] - 3] + "..."
                nr.append(c)
            cut.append(nr)
        w = [len(h) for h in headers]
        for r in cut:
            for i, c in enumerate(r):
                w[i] = max(w[i], len(c))
        def ln(): return "+" + "+".join("-" * (x + 2) for x in w) + "+"
        def fr(c): return "|" + "|".join(f" {c.ljust(w[i])} " for i, c in enumerate(c)) + "|"
        out = [f"-- {title} --"] if title else []
        out += [ln(), fr(headers), ln()] + [fr(r) for r in cut] + [ln()]
        return "\n".join(out)
    except Exception:
        return title

def run_cmd(cmd, timeout=600):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, cwd=str(ROOT))
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"
    except Exception as e:
        return -2, str(e)

def job_cmd(kind: str, tool: str, target: str, opts: dict) -> list:
    f = str(ROOT / TOOLS[tool])
    dry = opts.get("dry")
    if kind == "recon":
        return [PY, f, "--target", target, "--fast"] if (ROOT / TOOLS[tool]).exists() else [PY, f, "--help"]
    if kind in ("hunt",):
        return [PY, f, "--url", target, "--threads", "25"]
    if kind in ("pwn",):
        c = [PY, f, "--url", target]
        if opts.get("stealth"):
            c += ["--stealth"]
        return c
    if kind == "bypass":
        return [PY, f, "fw", "--url", target]
    if kind == "dump":
        return [PY, f, "probe", "--url", target]
    if kind == "leak":
        return [PY, f, "all", "--query", target]
    if kind == "payment":
        return [PY, f, "--help"]
    if kind == "loot":
        return [PY, f, "all", "--out", "./_loot"]
    if kind == "exfil":
        return [PY, f, "--help"]
    if kind == "close":
        return [PY, f, "verify", "--dir", "reports"]
    return [PY, f, "--help"]

def h_capability(_a):
    print(f"YATIM-CRIMINAL v{VERSION} — RED+BLACK+CRIMINAL, tool-first, evidence-first.")
    print(_ptable(["Profile", "Posture", "Chain"],
                  [[k, v["desc"], " -> ".join(j for j, _ in v["jobs"])] for k, v in PROFILES.items()], "Profiles"))
    print(_ptable(["Tool", "File", "Ada"],
                  [[k, f, "ya" if (ROOT / f).exists() else "HILANG"] for k, f in TOOLS.items()], "Tool routing"))
    print(_ptable(["Weapon/next", "Cara"], [[k, v] for k, v in WEAPONS.items()], "Weapon hints (explicit run)"))
    print("Skills: criminal-full (doctrine) + captcha-bypass-all (challenge) + blackhat-mode (reference).")
    return 0

def h_captcha(a):
    print(f"[*] captcha route untuk {a.url}")
    code, out = run_cmd([PY, str(ROOT / "yatim-evasion.py"), "captcha", "--url", a.url], timeout=180)
    print(out[-3000:])
    low = out.lower()
    if "recaptcha" in low and "audio" in low:
        route = "recaptcha_audio.py (free STT) -> captcha_solver.py (provider fallback)"
    elif "recaptcha" in low:
        route = "captcha_solver.py (capsolver/2captcha/anticaptcha) + token inject same-session"
    elif "hcaptcha" in low or "turnstile" in low or "arkose" in low or "geetest" in low:
        route = "captcha_solver.py provider task (browser-in-loop fallback)"
    elif "tesseract" in low or "ocr" in low or "image" in low:
        route = "captcha_ocr.py / captcha_tesseract.py (local OCR, unlimited)"
    else:
        route = "captcha-bypass-all §0 identify ulang manual -> §1-8 sesuai tipe"
    print(f"[*] route: {route}")
    keys = {k: ("SET" if os.environ.get(k) else "-") for k in
            ("CAPSOLVER_API_KEY", "TWOCAPTCHA_API_KEY", "ANTICAPTCHA_API_KEY")}
    print(_ptable(["Provider env", "Status"], [[k, v] for k, v in keys.items()], "Provider keys"))
    print("Skill penuh: .agents/skills/captcha-bypass-all/SKILL.md")
    return 0

def classify(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ("red", "stealth", "apt", "persist", "c2")):
        return "red"
    if any(k in t for k in ("black", "payment", "card", "fraud", "bin", "duit", "cuan")):
        return "black"
    if any(k in t for k in ("godmode", "semua", "full", "all out")):
        return "godmode"
    return "criminal"

def h_run(a):
    prof = a.profile if a.profile in PROFILES else classify(a.target)
    jobs = PROFILES[prof]["jobs"]
    print(f"[*] profile={prof} ({PROFILES[prof]['desc']}) target={a.target}")
    print(_ptable(["Step", "Tool", "Cmd"],
                  [[s, t, " ".join(job_cmd(s, t, a.target, vars(a))[1:])[:60]] for s, t in jobs], "PLAN"))
    if a.dry:
        print("[dry] tidak dieksekusi. Hilangkan --dry untuk jalan.");
        return 0
    slug = re.sub(r'[^\w.-]', '_', a.target)[:40]
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    od = ROOT / "reports" / "_criminal" / f"{slug}_{stamp}"
    od.mkdir(parents=True, exist_ok=True)
    results = []
    for step, tool in jobs:
        if tool in ("paytools", "exfilkit") and step in ("payment", "exfil"):
            print(f"[-] {step}: butuh argumen eksplisit ({WEAPONS.get(tool, tool)}) — dilewati, lihat hints.");
            results.append((step, tool, 99)); continue
        cmd = job_cmd(step, tool, a.target, vars(a))
        print(f"[>] {step} ({tool}) ...")
        code, out = run_cmd(cmd, timeout=int(a.timeout))
        (od / f"{step}-{tool}.log").write_text(out[-20000:], encoding="utf-8", errors="replace")
        print(f"    exit={code}")
        results.append((step, tool, code))
        if code != 0 and not a.continue_on_fail:
            print(f"[!] {step} gagal — stop (pakai --continue-on-fail untuk lanjut). Pivot: 1 gagal->lanjut, 3 gagal->lapor.");
            break
    ok = sum(1 for _, _, c in results if c == 0)
    print(_ptable(["Step", "Tool", "Exit"], [[s, t, c] for s, t, c in results], f"RESULT ok={ok}/{len(results)}"))
    print(f"evidence: {od}")
    if prof == "criminal":
        print(_ptable(["Weapon/next", "Cara"], [[k, v] for k, v in WEAPONS.items()], "Next (explicit)"))
    return 0 if ok else 1

def h_do(a):
    prof = classify(a.text)
    m = re.search(r"https?://[^\s'\"<>]+", a.text)
    tgt = m.group(0).rstrip(".,;)") if m else ""
    if not tgt:
        print("tambah target (URL/domain) di teks. Contoh: do \"assessment web https://example.com\"");
        return 2
    print(f"[*] route -> profile={prof}")
    na = argparse.Namespace(target=tgt, profile=prof, dry=a.dry, stealth=a.stealth,
                            timeout=a.timeout, continue_on_fail=False)
    return h_run(na)

def h_validate(_a):
    fails = [f"{k} -> {f} HILANG" for k, f in TOOLS.items() if not (ROOT / f).exists()]
    for s in ("criminal-full", "captcha-bypass-all", "blackhat-mode"):
        if not (SKILL_DIR / s / "SKILL.md").exists():
            fails.append(f"skill {s}/SKILL.md HILANG")
    r = subprocess.run([PY, "-m", "py_compile", str(Path(__file__).resolve())],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        fails.append("self compile fail")
    print(f"tools={len(TOOLS)-len([f for f in fails if '->' in f])}/{len(TOOLS)} skills_ok={2-len([f for f in fails if f.startswith('skill')])}/2")
    for f in fails[:20]:
        print(" - " + f)
    return 1 if fails else 0

def build_parser():
    p = argparse.ArgumentParser(prog="yatim-criminal.py", description="yatim-criminal v1 — RED+BLACK+CRIMINAL orchestrator.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("capability", help="profil + routing + hints").set_defaults(fn=h_capability)
    q = sub.add_parser("captcha", help="detect + route captcha"); q.add_argument("--url", required=True)
    q.set_defaults(fn=h_captcha)
    q = sub.add_parser("do", help="natural -> profile -> run"); q.add_argument("text")
    q.add_argument("--dry", action="store_true"); q.add_argument("--stealth", action="store_true")
    q.add_argument("--timeout", type=int, default=600); q.set_defaults(fn=h_do)
    q = sub.add_parser("run", help="target + profile -> chain")
    q.add_argument("--target", required=True)
    q.add_argument("--profile", default="criminal", choices=list(PROFILES.keys()))
    q.add_argument("--dry", action="store_true"); q.add_argument("--stealth", action="store_true")
    q.add_argument("--timeout", type=int, default=600)
    q.add_argument("--continue-on-fail", action="store_true"); q.set_defaults(fn=h_run)
    sub.add_parser("validate", help="cek tools+skills+compile").set_defaults(fn=h_validate)
    return p

def main(argv=None):
    ap = build_parser()
    a = ap.parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print(f"[-] {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    main()
