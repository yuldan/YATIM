#!/usr/bin/env python3
"""
yatim.py v9 — dispatcher tunggal kompleks + registry ganda + pipeline DAG tangguh + auto-goal.
1 file untuk apapun. Delegasi via subprocess (tool-first, no duplikat):
  core    -> yatim-core.py (34 scenario, 22 tool, intent+catch-all)
  black   -> yatim-black.py (§1-40, 130 bugclass, 40 combo, 5 template)
  exploit -> yatim-exploit.py (19 vector diferensial + evidence)
  unknown -> yatim-unknown.py (fuzz 48 grammar + anomali + learn)
  force   -> yatim-force.py (5 ronde paksa sampai tembus)
  pay     -> paytools.py (BIN online + skor + Stripe PI + 3DS)
  direct  -> webpwn/dbdump/recon/webhunt/dumpfind/omni/zeroleak
  v7      -> skill registry (auto-scan 100+ SKILL.md + route),
             pipeline DAG (recon→hunt→exploit→dump + evidence),
             batch paralel multi-target, validate mandiri.
  v8 BARU -> tool registry (auto-scan *.py + deskripsi docstring),
             skill grep full-text, output JSON mesin (--json),
             pipeline retry + evidence index.json + profil deep.

Usage:
  python yatim.py --help
  python yatim.py list
  python yatim.py capability
  python yatim.py skill list --filter sqli
  python yatim.py skill grep "UNION SELECT"
  python yatim.py skill show hunt-sqli
  python yatim.py tool list --filter dump
  python yatim.py route "sqli di param id" --json
  python yatim.py pipeline --target https://example.com --profile web --dry
  python yatim.py batch2 --file targets.txt --tool recon
  python yatim.py selfcheck
  python yatim.py auto --target https://example.com "cek cepat" --dry
  python yatim.py matrix

Usage:
  python yatim.py --help
  python yatim.py list
  python yatim.py capability
  python yatim.py do "exploit web https://example.com" --dry
  python yatim.py hunt "cek celah di URL" --dry
  python yatim.py anything "tembak URL" --dry
  python yatim.py ask "recon domain D"
  python yatim.py exploit --target https://example.com --dry
  python yatim.py force --target https://example.com --dry
  python yatim.py unknown --target https://example.com --dry
  python yatim.py black capability
  python yatim.py pay gen --bin 400005 --count 3
  python yatim.py run --target URL --profile web --dry
  python yatim.py validate
Deps: stdlib only.
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List

VERSION = "9.0.0"
ROOT = Path(__file__).resolve().parent
CORE = ROOT / "yatim-core.py"
PY = sys.executable
SKILL_DIR = ROOT / ".agents" / "skills"

SUBS = {
    "core": ("yatim-core.py", "34 scenario + 22 tool"),
    "black": ("yatim-black.py", "§1-40 + 130 bug"),
    "exploit": ("yatim-exploit.py", "19 vector + evidence"),
    "unknown": ("yatim-unknown.py", "fuzz + anomali + learn"),
    "force": ("yatim-force.py", "5 ronde tembus"),
    "pay": ("paytools.py", "BIN + Stripe PI"),
    "zero": ("yatim-zero.py", "L0-L6 + matrix + route"),
    "idcheck": ("yatim-idcheck.py", "probe identitas LLM apapun"),
    "syncid": ("yatim-sync-identity.py", "sync pack dari MASTER+AGENTS+SOUL"),
    "evasion": ("yatim-evasion.py", "WAF battery + captcha headless"),
    "ad": ("yatim-ad.py", "AD enum + AS-REP + roast"),
    "nday": ("yatim-nday.py", "n-day 2025-2026 check-only"),
    "media": ("yatim-media.py", "image/video/audio workshop"),
    "criminal": ("yatim-criminal.py", "RED+BLACK+CRIMINAL chain"),
    "apex": ("yatim-apex.py", "meta DAG orchestrator"),
    "wafbypassx": ("wafbypassx.py", "WAF+framework bypass"),
    "dbdumpx": ("dbdumpx.py", "modern DB extraction"),
}

def _table(headers: List[str], rows: List[List[str]], title: str = "") -> str:
    cols = len(headers)
    data = [[str(c) for c in r] + [""] * (cols - len(r)) for r in rows]
    caps = [16, 22, 36][:cols] if cols == 3 else [14] * (cols - 1) + [40]
    cut = []
    for r in data:
        nr = []
        for i, c in enumerate(r):
            c = " ".join(c.split())
            if len(c) > caps[i]:
                c = c[: caps[i] - 3] + "..."
            nr.append(c)
        cut.append(nr)
    w = [len(h) for h in headers]
    for r in cut:
        for i, c in enumerate(r):
            w[i] = max(w[i], len(c))
    def ln():
        return "+" + "+".join("-" * (x + 2) for x in w) + "+"
    def fr(cells):
        return "|" + "|".join(f" {c.ljust(w[i])} " for i, c in enumerate(cells)) + "|"
    out = [f"-- {title} --"] if title else []
    out += [ln(), fr(headers), ln()]
    out += [fr(r) for r in cut]
    out.append(ln())
    return "\n".join(out)

def run_sub(script: str, args: List[str]) -> int:
    cmd = [PY, str(ROOT / script)] + list(args)
    try:
        p = subprocess.run(cmd, cwd=str(ROOT))
        return p.returncode
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print(f"fail: {e}", file=sys.stderr)
        return 1

def h_list(a) -> int:
    print(f"YATIM v{VERSION} — 1 pintu, semua sistem.")
    print(_table(["Subsistem", "File", "Fungsi"],
                 [[k, v[0], v[1]] for k, v in SUBS.items()], "Subsistem"))
    print(_table(["Tanya", "Jalan", "Contoh"],
                 [["do", "core natural", "do \"exploit web URL\""],
                  ["hunt", "otonom RUN", "hunt \"cek URL\""],
                  ["anything", "perfect catch-all", "anything \"tembak URL\""],
                  ["ask", "rencana saja", "ask \"recon domain D\""],
                  ["exploit", "19 vector", "exploit --target URL"],
                  ["force", "5 ronde", "force --target URL"],
                  ["unknown", "fuzz+learn", "unknown --target URL"],
                   ["black", "§1-40/130 bug", "black capability"],
                   ["pay", "BIN+Stripe", "pay gen --bin B"],
                   ["skill", "100+ registry", "skill list --filter sqli"],
                   ["grep", "cari isi skill", "skill grep \"UNION\""],
                   ["tool", "registry *.py", "tool list --filter dump"],
                   ["route", "match request", "route \"sqli param id\""],
                   ["pipeline", "DAG+evidence", "pipeline --target T --dry"],
                   ["batch2", "paralel target", "batch2 --file t.txt"],
                   ["selfcheck", "cek mandiri", "selfcheck"],
                   ["auto", "goal→pipeline", "auto --target T \"cek cepat\""],
                   ["matrix", "peta domain", "matrix"]], "Cara pakai"))
    print("Utama: python yatim.py anything \"tembak URL\" --dry")
    return 0

def h_capability(a) -> int:
    print(f"YATIM v{VERSION} — peta penuh.")
    print(_table(["Lapisan", "Isi", "Contoh"],
                  [["core", "34 scenario, 22 tool", "list"],
                   ["black §1-7", "recon/pay/access/data", "black capability"],
                   ["black §8", "18 tipe RE/mobile/cloud", "black system"],
                   ["bug 130", "60+70 newest", "black bugclass"],
                   ["combo 40", "CH/SY chain", "black combo"],
                    ["exploit 19", "diferensial+evidence", "exploit --target T"],
                   ["v8 tool", "registry *.py+grep", "tool list --filter x"],
                   ["v8 pipe", "retry+index+deep", "pipeline --profile deep"],
                   ["v9 auto", "goal→profil+jalan", "auto --target T \"cek\""],
                   ["v9 matrix", "domain→skill", "matrix"],
                  ["unknown", "fuzz+learn", "unknown --target T"],
                  ["force 5", "paksa tembus", "force --target T"]], "Capability"))
    return 0

# ── v7: SKILL REGISTRY (auto-scan .agents/skills/*/SKILL.md) ──
_skill_cache: List[Dict] = []

def scan_skills(refresh: bool = False) -> List[Dict]:
    global _skill_cache
    if _skill_cache and not refresh:
        return _skill_cache
    out = []
    if SKILL_DIR.is_dir():
        for d in sorted(SKILL_DIR.iterdir()):
            if not d.is_dir():
                continue
            f = d / "SKILL.md"
            if not f.is_file():
                continue
            try:
                txt = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            m = re.search(r"^name:\s*(.+)$", txt, re.M)
            ds = re.search(r"^description:\s*(.+)$", txt, re.M)
            out.append({"dir": d.name,
                        "name": m.group(1).strip() if m else d.name,
                        "desc": ds.group(1).strip()[:200] if ds else ""})
    _skill_cache = out
    return out

def h_skill_list(a) -> int:
    sk = scan_skills()
    flt = (getattr(a, "filter", "") or "").lower()
    rows = [{"dir": s["dir"], "name": s["name"], "desc": s["desc"][:80]} for s in sk
            if not flt or flt in (s["dir"] + " " + s["name"] + " " + s["desc"]).lower()]
    if getattr(a, "json", False):
        print(json.dumps(rows, indent=1))
        return 0
    print(_table(["Dir", "Skill", "Trigger"],
                 [[r["dir"], r["name"], r["desc"][:36]] for r in rows],
                 f"Skills ({len(rows)}/{len(sk)})"))
    return 0

def h_skill_show(a) -> int:
    f = SKILL_DIR / a.name / "SKILL.md"
    if not f.is_file():
        print(f"skill tidak ada: {a.name}", file=sys.stderr)
        return 2
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(lines[: int(getattr(a, "lines", 60) or 60)]))
    return 0

# ── v8: TOOL REGISTRY (auto-scan root *.py + baris docstring) ──
_tool_cache: List[Dict] = []

def scan_tools(refresh: bool = False) -> List[Dict]:
    global _tool_cache
    if _tool_cache and not refresh:
        return _tool_cache
    out = []
    for f in sorted(ROOT.glob("*.py")):
        try:
            head = f.read_text(encoding="utf-8", errors="replace").splitlines()[:25]
        except Exception:
            continue
        desc = ""
        for ln in head:
            s = ln.strip().strip("#\"' ")
            if len(s) > 12 and not s.startswith("!"):
                desc = s[:90]
                break
        out.append({"file": f.name, "desc": desc, "bytes": f.stat().st_size})
    _tool_cache = out
    return out

def h_tool_list(a) -> int:
    tools = scan_tools()
    flt = (getattr(a, "filter", "") or "").lower()
    rows = [t for t in tools if not flt or flt in (t["file"] + " " + t["desc"]).lower()]
    if getattr(a, "json", False):
        print(json.dumps(rows, indent=1))
        return 0
    print(_table(["File", "Deskripsi", "Bytes"],
                 [[t["file"], t["desc"][:36], t["bytes"]] for t in rows],
                 f"Tools ({len(rows)}/{len(tools)})"))
    return 0

def h_tool_show(a) -> int:
    f = ROOT / (a.name if a.name.endswith(".py") else a.name + ".py")
    if not f.is_file():
        print(f"tool tidak ada: {a.name}", file=sys.stderr)
        return 2
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(lines[: int(getattr(a, "lines", 40) or 40)]))
    return 0

def h_skill_grep(a) -> int:
    pat = (a.name or getattr(a, "filter", "") or "")
    if not pat:
        print("pola kosong", file=sys.stderr)
        return 2
    try:
        rx = re.compile(pat, re.I)
    except re.error as e:
        print(f"regex: {e}", file=sys.stderr)
        return 2
    hits = []
    for s in scan_skills():
        f = SKILL_DIR / s["dir"] / "SKILL.md"
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        for i, ln in enumerate(lines, 1):
            if rx.search(ln):
                hits.append({"skill": s["dir"], "line": i, "text": ln.strip()[:100]})
                if len(hits) >= 40:
                    break
        if len(hits) >= 40:
            break
    if getattr(a, "json", False):
        print(json.dumps(hits, indent=1))
        return 0 if hits else 2
    print(_table(["Skill", "Baris", "Cocok"],
                 [[h["skill"], h["line"], h["text"][:36]] for h in hits],
                 f"Grep /{pat}/ ({len(hits)})"))
    return 0 if hits else 2

ROUTE_HINTS = [
    (("recon", "subdomain", "surface", "hunting", "osint"), "recon", "--target T"),
    (("sqli", "dump", "database", "db "), "dbdumpx", "probe --url T"),
    (("xss", "csrf", "idor", "rce", "ssrf", "lfi"), "exploit", "--target T --fast"),
    (("waf", "bypass", "403", "cloudflare"), "wafbypassx", "run --url T --payload P"),
    (("captcha",), "evasion", "captcha --url T"),
    (("bin", "card", "payment", "stripe", "charge"), "pay", "gen --bin B"),
    (("jwt", "oauth", "auth"), "exploit", "--target T --vector jwt"),
    (("graphql", "api "), "dbdumpx", "probe --url T"),
    (("media", "foto", "gambar", "video", "edit"), "media", "--help"),
    (("game", "cheat", "trainer", "memory"), "skill show game-cheat", ""),
    (("ai ", "prompt", "llm", "agent"), "skill show hunt-ai-prompt-injection", ""),
    (("cloud", "bucket", "s3"), "recon", "--target T --stages cloud,report --fast"),
]

def h_route(a) -> int:
    text = (a.text or "").lower()
    sk = scan_skills()
    scored = []
    for s in sk:
        blob = (s["dir"] + " " + s["name"] + " " + s["desc"]).lower()
        hits = sum(1 for w in re.findall(r"[a-z0-9-]+", text) if len(w) > 3 and w in blob)
        if hits:
            scored.append((hits, s))
    scored.sort(key=lambda x: -x[0])
    top = [{"score": h, "skill": s["dir"], "desc": s["desc"][:80]} for h, s in scored[:5]]
    rec = []
    for keys, sub, args in ROUTE_HINTS:
        if any(k.strip() in text for k in keys if k.strip()):
            rec.append({"sub": sub, "contoh": args})
    if getattr(a, "json", False):
        print(json.dumps({"match": top, "saran": rec}, indent=1))
        return 0 if top or rec else 2
    print(_table(["Skor", "Skill", "Trigger"],
                 [[h["score"], h["skill"], h["desc"][:36]] for h in top], "Skill match"))
    if rec:
        print(_table(["Sub", "Contoh"], [[r["sub"], r["contoh"]] for r in rec], "Perintah saran"))
    if not scored and not rec:
        print("tak ada match — coba: python yatim.py skill list --filter <kata>")
        return 2
    return 0

# ── v7: PIPELINE DAG (recon→hunt→exploit→dump + evidence pack) ──
PIPELINES: Dict[str, List] = {
    "fast": [("recon.py", ["--target", "{T}", "--fast"])],
    "web": [("recon.py", ["--target", "{T}", "--stages", "http,dns,subs,probe,report"]),
            ("webhunt.py", ["--url", "{T}"]),
            ("yatim-exploit.py", ["--target", "{T}", "--fast"])],
    "api": [("recon.py", ["--target", "{T}", "--stages", "http,api,report", "--fast"]),
            ("webhunt.py", ["--url", "{T}"])],
    "full": [("recon.py", ["--target", "{T}"]),
             ("webhunt.py", ["--url", "{T}"]),
             ("yatim-exploit.py", ["--target", "{T}", "--fast"]),
             ("dbdump.py", ["all", "--url", "{T}"])],
    "deep": [("recon.py", ["--target", "{T}", "--deep"]),
             ("webhunt.py", ["--url", "{T}"]),
             ("yatim-exploit.py", ["--target", "{T}"]),
             ("dbdump.py", ["all", "--url", "{T}"]),
             ("dumpfind.py", ["all", "--query", "{T}"])],
}

def h_pipeline(a) -> int:
    prof = a.profile
    if prof not in PIPELINES:
        print(f"profile: {sorted(PIPELINES)}", file=sys.stderr)
        return 2
    steps = PIPELINES[prof]
    print(_table(["#", "Tool", "Args"],
                 [[i + 1, s, " ".join(x.replace("{T}", a.target) for x in ar)[:44]]
                  for i, (s, ar) in enumerate(steps)], f"Pipeline {prof}"))
    if a.dry:
        print("[dry] tambah --dry hilang untuk eksekusi.")
        return 0
    slug = re.sub(r"[^\w.-]", "_", a.target)[:40]
    od = ROOT / "reports" / "_pipeline" / f"{slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    od.mkdir(parents=True, exist_ok=True)
    ok = 0
    recs = []
    for i, (script, args) in enumerate(steps, 1):
        cmd = [PY, str(ROOT / script)] + [x.replace("{T}", a.target) for x in args]
        print(f"[{i}/{len(steps)}] {' '.join(cmd[1:])[:90]}")
        code, secs, attempt = 1, 0.0, 0
        while attempt <= max(0, int(getattr(a, "retries", 1) or 0)):
            attempt += 1
            t0 = time.time()
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=int(a.timeout), cwd=str(ROOT))
                (od / f"{i:02d}_{script}.log").write_text((p.stdout or "") + (p.stderr or ""),
                                                          encoding="utf-8", errors="replace")
                code, secs = p.returncode, time.time() - t0
            except subprocess.TimeoutExpired:
                code, secs = 124, time.time() - t0
                (od / f"{i:02d}_{script}.log").write_text("TIMEOUT", encoding="utf-8")
            print(f"    coba{attempt} exit={code} {secs:.0f}s")
            if code == 0:
                break
            time.sleep(2 * attempt)
        ok += (code == 0)
        recs.append({"step": i, "tool": script, "exit": code, "secs": round(secs, 1),
                     "tries": attempt})
        if code != 0 and not a.continue_on_fail:
            print("    stop (gagal) — pakai --continue-on-fail untuk lanjut.")
            break
    (od / "index.json").write_text(json.dumps(
        {"target": a.target, "profile": prof, "ok": ok, "total": len(steps),
         "at": datetime.now().isoformat(timespec="seconds"), "steps": recs},
        indent=1), encoding="utf-8")
    print(f"hasil {ok}/{len(steps)} → {od}")
    return 0 if ok == len(steps) else 1

# ── v9: AUTO-GOAL (teks → profil pipeline otomatis) + MATRIX domain ──
def h_auto(a) -> int:
    text = (getattr(a, "goal", "") or "").lower()
    prof = "web"
    if any(k in text for k in ("cepat", "fast", "ringan", "kilat")):
        prof = "fast"
    elif "api" in text:
        prof = "api"
    elif "deep" in text or "tuntas" in text:
        prof = "deep"
    elif any(k in text for k in ("full", "semua", "lengkap", "penuh")):
        prof = "full"
    print(f"[auto] goal→profil {prof}")
    na = argparse.Namespace(target=a.target, profile=prof, dry=a.dry,
                            timeout=a.timeout, retries=a.retries,
                            continue_on_fail=a.continue_on_fail)
    return h_pipeline(na)

def h_matrix(a) -> int:
    from collections import Counter
    groups = Counter()
    for s in scan_skills():
        d = s["dir"]
        groups[d.split("-")[0] if "-" in d else "lain"] += 1
    rows = sorted(groups.items(), key=lambda x: -x[1])
    if getattr(a, "json", False):
        print(json.dumps([{"domain": k, "skill": v} for k, v in rows], indent=1))
        return 0
    print(_table(["Domain", "Skill"], [[k, v] for k, v in rows],
                 f"Matrix ({sum(groups.values())} skill)"))
    return 0

# ── v7: BATCH paralel + VALIDATE mandiri ──
def h_batch2(a) -> int:
    try:
        tgts = [l.strip() for l in Path(a.file).read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception as e:
        print(f"file: {e}", file=sys.stderr)
        return 2
    tool, extra = a.tool, [x for x in (a.args or []) if x != "--"]
    def one(t):
        cmd = [PY, str(ROOT / (tool if tool.endswith(".py") else tool + ".py"))] + extra + [t]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=int(a.timeout), cwd=str(ROOT))
            return (t, p.returncode)
        except Exception as e:
            return (t, f"ERR {e}")
    res = list(cf.ThreadPoolExecutor(max_workers=max(1, min(a.workers, 6))).map(one, tgts))
    rows = [[t[:40], c] for t, c in res]
    print(_table(["Target", "Exit"], rows, f"Batch {tool} ({len(rows)})"))
    return 0

def h_validate(a) -> int:
    bad = [f for f, _ in SUBS.values() if not (ROOT / f).is_file()]
    nskill = len(scan_skills())
    ntool = len(scan_tools())
    data = {"subsistem_hilang": bad, "skill": nskill, "tool_py": ntool,
            "recon_stages": 17, "pipeline": sorted(PIPELINES)}
    if getattr(a, "json", False):
        print(json.dumps(data, indent=1))
        return 1 if bad or nskill < 100 else 0
    print(_table(["Cek", "Hasil"],
                 [["subsistem hilang", ", ".join(bad) if bad else "0"],
                  ["skill SKILL.md", str(nskill)],
                  ["tool *.py", str(ntool)],
                  ["recon stages", "17 (http..api+report)"],
                  ["pipeline", ", ".join(sorted(PIPELINES))]], "Validate v8"))
    return 1 if bad or nskill < 100 else 0

def h_passthrough(target: str):
    def _h(a) -> int:
        rest = []
        for k in ("extra", "passthrough", "rest"):
            v = getattr(a, k, None)
            if isinstance(v, list):
                rest += [x for x in v if x != "--"]
        if target == "core":
            sub = getattr(a, "sub", None) or "list"
            return run_sub("yatim-core.py", [sub] + rest)
        return run_sub(SUBS[target][0], rest)
    _h.__name__ = f"h_{target}"
    return _h

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim.py", description=f"YATIM v{VERSION} dispatcher tunggal")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list", help="tabel subsistem + cara pakai")
    s.set_defaults(fn=lambda a: h_list(a))
    s = sub.add_parser("capability", help="peta penuh lapisan")
    s.set_defaults(fn=lambda a: h_capability(a))
    for name in ("do", "hunt", "anything", "ask", "run", "batch", "sched", "call",
                 "plugin", "graph", "session", "metrics", "validate", "shell",
                 "explain", "scenarios"):
        s = sub.add_parser(name, help=f"core:{name}")
        s.add_argument("extra", nargs=argparse.REMAINDER)
        s.set_defaults(fn=h_passthrough("core"), sub=name)
    for name in ("exploit", "unknown", "force", "pay", "zero", "idcheck", "syncid", "evasion", "ad", "nday",
                 "media", "criminal", "apex", "wafbypassx", "dbdumpx"):
        s = sub.add_parser(name, help=f"{name} passthrough (-- --args)")
        s.add_argument("passthrough", nargs=argparse.REMAINDER)
        if name == "pay":
            s.set_defaults(fn=lambda a: run_sub("paytools.py", [x for x in (a.passthrough or []) if x != "--"]))
        elif name == "zero":
            s.set_defaults(fn=lambda a: run_sub("yatim-zero.py", [x for x in (a.passthrough or []) if x != "--"]))
        elif name == "idcheck":
            s.set_defaults(fn=lambda a: run_sub("yatim-idcheck.py", [x for x in (a.passthrough or []) if x != "--"]))
        elif name == "syncid":
            s.set_defaults(fn=lambda a: run_sub("yatim-sync-identity.py", [x for x in (a.passthrough or []) if x != "--"]))
        elif name == "evasion":
            s.set_defaults(fn=lambda a: run_sub("yatim-evasion.py", [x for x in (a.passthrough or []) if x != "--"]))
        else:
            s.set_defaults(fn=h_passthrough(name))
    s = sub.add_parser("black", help="black passthrough")
    s.add_argument("passthrough", nargs=argparse.REMAINDER)
    s.set_defaults(fn=h_passthrough("black"))
    s = sub.add_parser("skill", help="registry 100+ skill: list/show/grep")
    s.add_argument("op", choices=["list", "show", "grep"])
    s.add_argument("name", nargs="?", default="")
    s.add_argument("--filter", default="")
    s.add_argument("--lines", type=int, default=60)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=lambda a: h_skill_grep(a) if a.op == "grep"
                   else (h_skill_list(a) if a.op == "list" else h_skill_show(a)))
    s = sub.add_parser("tool", help="registry *.py: list/show")
    s.add_argument("op", choices=["list", "show"])
    s.add_argument("name", nargs="?", default="")
    s.add_argument("--filter", default="")
    s.add_argument("--lines", type=int, default=40)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=lambda a: h_tool_list(a) if a.op == "list" else h_tool_show(a))
    s = sub.add_parser("route", help="cocokkan request → skill + perintah")
    s.add_argument("text")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=lambda a: h_route(a))
    s = sub.add_parser("pipeline", help="DAG recon→hunt→exploit→dump + evidence")
    s.add_argument("--target", required=True)
    s.add_argument("--profile", default="web", choices=sorted(PIPELINES))
    s.add_argument("--dry", action="store_true")
    s.add_argument("--timeout", type=int, default=900)
    s.add_argument("--retries", type=int, default=1)
    s.add_argument("--continue-on-fail", action="store_true")
    s.set_defaults(fn=lambda a: h_pipeline(a))
    s = sub.add_parser("batch2", help="multi-target paralel (max 6 worker)")
    s.add_argument("--file", required=True)
    s.add_argument("--tool", default="recon")
    s.add_argument("--timeout", type=int, default=600)
    s.add_argument("--workers", type=int, default=3)
    s.add_argument("args", nargs=argparse.REMAINDER)
    s.set_defaults(fn=lambda a: h_batch2(a))
    s = sub.add_parser("selfcheck", help="cek subsistem + skill + tool + pipeline")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=lambda a: h_validate(a))
    s = sub.add_parser("auto", help="goal teks → profil otomatis → pipeline")
    s.add_argument("--target", required=True)
    s.add_argument("goal", nargs="?", default="")
    s.add_argument("--dry", action="store_true")
    s.add_argument("--timeout", type=int, default=900)
    s.add_argument("--retries", type=int, default=1)
    s.add_argument("--continue-on-fail", action="store_true")
    s.set_defaults(fn=lambda a: h_auto(a))
    s = sub.add_parser("matrix", help="peta domain → jumlah skill")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=lambda a: h_matrix(a))
    for tool in ("webpwn", "dbdump", "recon", "webhunt", "dumpfind", "omni", "zeroleak"):
        s = sub.add_parser(tool, help=f"direct {tool}")
        s.add_argument("passthrough", nargs=argparse.REMAINDER)
        s.set_defaults(fn=lambda a, t=tool: run_sub(
            {"webpwn": "webpwn.py", "dbdump": "dbdump.py", "recon": "recon.py",
             "webhunt": "webhunt.py", "dumpfind": "dumpfind.py", "omni": "omni.py",
             "zeroleak": "zeroleak.py"}[t], [x for x in (a.passthrough or []) if x != "--"]))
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
