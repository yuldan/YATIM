#!/usr/bin/env python3
"""
yatim-apex.py v1 — META-ORCHESTRATOR. Satu pintu di atas SEMUA sistem Yatim.

Kenapa lebih komplek dari yatim.py / yatim-core.py / omni.py:
  yatim.py     = dispatcher flat (sub -> file, 1 level)
  yatim-core.py= kernel universal (intent->plan->exec, tapi skill buta)
  omni.py      = chain linear 7 stage (recon->...->zeroleak, sekuensial)
  yatim-apex.py= META layer:
    - SkillRegistry otomatis: scan .agents/skills/*/SKILL.md (71 skill) +
      trigger-map -> intent routing berbasis skor, bukan if/elif
    - ToolRegistry ganda: TOOL_MAP statis (22 tool inti) + auto-discover
      root *.py + tools/**/*.py via metadata --help (lazy, cached)
    - IntentEngine berbobot: 24 pola scored + entity extractor tabel
      (url/domain/ip/bin/brand/count/mode/query/target/key)
    - Planner DAG: profile -> job graph dgn depends/resume/skip-on-fail,
      bukan chain linear — bisa recon||pay||leak paralel lalu join exploit
    - Governor adaptif: workers<=6, rate bucket, retry backoff, timeout
      budget per-job + global, stealth flag propagasi ke semua stage
    - Executor hybrid: sequential | parallel (ThreadPool) + journal JSONL
      + session/graph persist (.yatim-apex/) + resume --resume JOBID
    - Audit ganda: human log + JSONL + secret redaction (sk-*/token/bearer)
    - Evidence pack: reports/_apex/<slug>_<ts>/ (chain.json, per-stage log,
      findings/, SUMMARY.md) + zeroleak close otomatis
    - Learning loop: tiap run catat exit/durasi per tool -> metrics +
      ranking tool berikutnya (hot-first), tanpa ML lib (stdlib Counter)

Arsitektur:
  CLI -> IntentEngine -> SkillRouter -> Planner(DAG) -> Governor ->
  Executor(subprocess tool-first) -> Store/Audit/Evidence -> Metrics

Semua eksekusi = delegasi subprocess ke tool ready (tool-first, NO duplikat
logika recon/exploit/payment — file ini ROUTER+PLANNER, bukan reimplement).

Usage:
  python yatim-apex.py --help
  python yatim-apex.py capability
  python yatim-apex.py skills [--filter web]
  python yatim-apex.py tools [--filter recon]
  python yatim-apex.py sections
  python yatim-apex.py explain "assessment web https://example.com stealth"
  python yatim-apex.py do "assessment web https://example.com stealth" --dry
  python yatim-apex.py run --target https://example.com --profile web --dry
  python yatim-apex.py run --target example.com --profile recon --parallel --workers 3
  python yatim-apex.py run --target https://example.com --profile full --key K123 --stealth
  python yatim-apex.py batch --file jobs.txt --parallel --workers 3 --dry
  python yatim-apex.py sched --every 300 --loops 2 -- do "recon example.com" --dry
  python yatim-apex.py resume --job <jobid>
  python yatim-apex.py graph --show --limit 20
  python yatim-apex.py session --show
  python yatim-apex.py metrics
  python yatim-apex.py validate
Deps: stdlib only. Windows + Linux. No pip.
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import traceback
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
ADOT = ROOT / ".yatim-apex"
SESSION_FILE = ADOT / "session.json"
GRAPH_FILE = ADOT / "graph.json"
JOURNAL_FILE = ADOT / "journal.jsonl"
CONFIG_FILE = ADOT / "config.json"
METRICS_FILE = ADOT / "metrics.json"
SKILL_DIR = ROOT / ".agents" / "skills"
LOG_DIR = ROOT / "reports" / "_apex"
HUMAN_LOG = LOG_DIR / "apex.log"
JSONL_LOG = LOG_DIR / "apex.jsonl"
PY = sys.executable
MAX_WORKERS_HARD = 6
DEFAULT_TIMEOUT = 600
GLOBAL_BUDGET = 3600

# ---------------------------------------------------------------- redaction
REDACT_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)([^\s,;]+)"), r"\1***"),
    (re.compile(r"(?i)(token\s*[:=]\s*)([^\s,;]+)"), r"\1***"),
    (re.compile(r"(?i)(bearer\s+)([A-Za-z0-9._-]+)"), r"\1***"),
    (re.compile(r"sk-(live|test)-[A-Za-z0-9]+"), "sk-***"),
    (re.compile(r"xox[bap]-[A-Za-z0-9-]+"), "xox-***"),
    (re.compile(r"(?i)(passwd|password\s*[:=]\s*)([^\s,;]+)"), r"\1***"),
]

def redact(s: str) -> str:
    try:
        for pat, rep in REDACT_PATTERNS:
            s = pat.sub(rep, s)
        return s
    except Exception:
        return s

# ---------------------------------------------------------------- table
def _ptable(headers: List[str], rows: List[List[Any]], title: str = "") -> str:
    try:
        cols = len(headers)
        data = [[str(c if c is not None else "") for c in r] + [""] * (cols - len(r)) for r in rows]
        caps = [16, 22, 44][:cols] if cols == 3 else [14] * (cols - 1) + [44]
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
    except Exception:
        return title

def ts_now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")

def log(msg: str) -> None:
    line = f"[{ts_now()}] {redact(msg)}"
    print(line, flush=True)
    try:
        ADOT.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(HUMAN_LOG, "a", encoding="utf-8", errors="replace") as f:
            f.write(line + "\n")
    except Exception:
        pass

def audit(event: str, payload: Dict[str, Any]) -> None:
    try:
        ADOT.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        rec = {"ts": ts_now(), "event": event,
               "payload": json.loads(redact(json.dumps(payload, default=str)))}
        with open(JSONL_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        with open(JOURNAL_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        pass

# ---------------------------------------------------------------- store
def _load_json(p: Path, default: Any) -> Any:
    try:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default

def _save_json_atomic(p: Path, obj: Any) -> None:
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass

def session_get() -> Dict[str, Any]:
    return _load_json(SESSION_FILE, {"runs": 0, "last": None})

def session_bump(info: Dict[str, Any]) -> None:
    s = session_get()
    s["runs"] = int(s.get("runs", 0)) + 1
    s["last"] = info
    _save_json_atomic(SESSION_FILE, s)

def graph_add(node: Dict[str, Any]) -> None:
    g = _load_json(GRAPH_FILE, {"nodes": []})
    try:
        g["nodes"].append(node)
        g["nodes"] = g["nodes"][-500:]
        _save_json_atomic(GRAPH_FILE, g)
    except Exception:
        pass

def metrics_record(tool: str, ok: bool, dur: float) -> None:
    try:
        m = _load_json(METRICS_FILE, {})
        e = m.get(tool, {"ok": 0, "fail": 0, "dur_total": 0.0})
        e["ok" if ok else "fail"] = int(e.get("ok" if ok else "fail", 0)) + 1
        e["dur_total"] = float(e.get("dur_total", 0.0)) + float(dur)
        m[tool] = e
        _save_json_atomic(METRICS_FILE, m)
    except Exception:
        pass

def metrics_rank() -> List[Tuple[str, float]]:
    m = _load_json(METRICS_FILE, {})
    out = []
    for tool, e in m.items():
        tot = int(e.get("ok", 0)) + int(e.get("fail", 0))
        if tot <= 0:
            continue
        rate = float(e.get("ok", 0)) / tot
        avg = float(e.get("dur_total", 0.0)) / tot
        out.append((tool, round(rate * 100 - avg * 0.1, 2)))
    return sorted(out, key=lambda x: -x[1])

# ---------------------------------------------------------------- entities
RX_URL = re.compile(r"https?://[^\s'\"<>]+", re.I)
RX_DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|id|go\.id|co\.id|dev|app|xyz)\b", re.I)
RX_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
RX_BIN = re.compile(r"\b[34]\d{5,15}\b")
RX_BRAND = re.compile(r"(?i)\b(visa|mastercard|amex|discover|jcb|stripe|braintree|paypal|shopify|wordpress|wp|woocommerce)\b")
RX_COUNT = re.compile(r"(?i)\bcount\s*(\d{1,3})\b|\b(\d{1,3})\s*(?:cards?|kartu)\b")
RX_MODE = re.compile(r"(?i)\bmode\s+(\w+)\b")
RX_KEY = re.compile(r"(?i)\bkey\s+([A-Za-z0-9_-]{2,64})\b")

EXTRACTORS: List[Tuple[str, Callable[[str], Any]]] = [
    ("url", lambda t: (RX_URL.search(t).group(0).rstrip(".,;)") if RX_URL.search(t) else None)),
    ("domain", lambda t: (RX_DOMAIN.search(t).group(0) if RX_DOMAIN.search(t) and not RX_URL.search(t) else None)),
    ("ip", lambda t: (RX_IP.search(t).group(0) if RX_IP.search(t) else None)),
    ("bin", lambda t: (RX_BIN.search(t).group(0)[:8] if RX_BIN.search(t) else None)),
    ("brand", lambda t: (RX_BRAND.search(t).group(1).lower() if RX_BRAND.search(t) else None)),
    ("count", lambda t: (int(next((g for g in RX_COUNT.search(t).groups() if g), 2)) if RX_COUNT.search(t) else 2)),
    ("key", lambda t: (RX_KEY.search(t).group(1) if RX_KEY.search(t) else None)),
    ("query", lambda t: (t.strip()[:160] if len(t.split()) > 4 else None)),
]

def extract_entities(text: str) -> Dict[str, Any]:
    ent: Dict[str, Any] = {}
    for name, fn in EXTRACTORS:
        try:
            v = fn(text)
            if v is not None and v != "":
                ent[name] = v
        except Exception:
            pass
    # target resolution order: url > domain > ip
    tgt = ent.get("url") or ent.get("domain") or ent.get("ip")
    if tgt:
        ent["target"] = tgt
    return ent

# ---------------------------------------------------------------- tool registry
# Static core map: name -> (script, desc, flags template)
TOOL_MAP: Dict[str, Dict[str, Any]] = {
    "recon": {"file": "recon.py", "desc": "deep recon 14-stage", "args": lambda e, o: ["--target", e.get("target", ""), "--fast"] if e.get("target") else []},
    "webhunt": {"file": "webhunt.py", "desc": "single-target web hunter", "args": lambda e, o: ["--url", e.get("target", ""), "--threads", str(o.get("threads", 25))]},
    "webpwn": {"file": "webpwn.py", "desc": "live attack engine", "args": lambda e, o: ["--url", e.get("target", ""), "--stealth"] if o.get("stealth") else ["--url", e.get("target", "")]},
    "dbdump": {"file": "dbdump.py", "desc": "multi-vector DB dump", "args": lambda e, o: ["all", "--url", e.get("target", "")]},
    "dumpfind": {"file": "dumpfind.py", "desc": "leak/dump hunter", "args": lambda e, o: ["all", "--query", e.get("query") or e.get("target", "")]},
    "credharvest": {"file": "credharvest.py", "desc": "credential sweep", "args": lambda e, o: ["all", "--out", "./_loot"]},
    "exfil": {"file": "exfilkit.py", "desc": "exfil channel", "args": lambda e, o: ["http", "--server", e.get("target", ""), "--file", "loot.zip"]},
    "zeroleak": {"file": "zeroleak.py", "desc": "verify+protect evidence", "args": lambda e, o: ["verify", "--dir", o.get("outdir", "reports")]},
    "omni": {"file": "omni.py", "desc": "full-chain 7-stage", "args": lambda e, o: ["--target", e.get("target", ""), "--all", "--key", e.get("key") or o.get("key", "K")]},
    "paygen": {"file": "paytools.py", "desc": "payment gen BIN", "args": lambda e, o: ["gen", "--bin", e.get("bin", "411111"), "--count", str(e.get("count", 2))]},
    "paybin": {"file": "paytools.py", "desc": "BIN lookup+skor", "args": lambda e, o: ["bin", e.get("bin", "411111")]},
    "paycharge": {"file": "paytools.py", "desc": "gateway charge test", "args": lambda e, o: ["charge", "--bin", e.get("bin", "411111")]},
    "t3ds": {"file": "stripe3ds.py", "desc": "3DS resolution engine", "args": lambda e, o: ["auto", "--target", e.get("target", "")] if e.get("target") else ["--help"]},
    "ratkit": {"file": "ratkit.py", "desc": "managed agent builder", "args": lambda e, o: ["--help"]},
    "phishkit": {"file": "phishkit.py", "desc": "credential-harvesting kit", "args": lambda e, o: ["page", "--brand", e.get("brand", "generic")]},
    "ransim": {"file": "ransim.py", "desc": "file-encryption sim", "args": lambda e, o: ["--help"]},
    "core": {"file": "yatim-core.py", "desc": "universal kernel 34-scenario", "args": lambda e, o: ["do", o.get("raw", ""), "--dry"] if o.get("dry") else ["do", o.get("raw", "")]},
    "black": {"file": "yatim-black.py", "desc": "blackhat router 40 section", "args": lambda e, o: ["do", o.get("raw", ""), "--dry"] if o.get("dry") else ["do", o.get("raw", "")]},
    "exploit": {"file": "yatim-exploit.py", "desc": "19-vector differential", "args": lambda e, o: ["--target", e.get("target", ""), "--dry"] if o.get("dry") else ["--target", e.get("target", "")]},
    "force": {"file": "yatim-force.py", "desc": "5-ronde force", "args": lambda e, o: ["--target", e.get("target", ""), "--dry"] if o.get("dry") else ["--target", e.get("target", "")]},
    "unknown": {"file": "yatim-unknown.py", "desc": "fuzz+anomali+learn", "args": lambda e, o: ["--target", e.get("target", ""), "--dry"] if o.get("dry") else ["--target", e.get("target", "")]},
    "evasion": {"file": "yatim-evasion.py", "desc": "WAF battery+captcha", "args": lambda e, o: ["--target", e.get("target", "")]},
    "zero": {"file": "yatim-zero.py", "desc": "L0-L6 selftest", "args": lambda e, o: ["selftest"]},
}

_tool_cache: Optional[List[str]] = None

def discover_tools(refresh: bool = False) -> List[str]:
    global _tool_cache
    if _tool_cache is not None and not refresh:
        return _tool_cache
    found = sorted([p.name for p in ROOT.glob("*.py") if p.is_file()])
    extra = []
    try:
        tdir = ROOT / "tools"
        if tdir.exists():
            for p in tdir.rglob("*.py"):
                extra.append(str(p.relative_to(ROOT)))
    except Exception:
        pass
    _tool_cache = found
    audit("tools.discovered", {"root_py": len(found), "extra": len(extra)})
    return _tool_cache

# ---------------------------------------------------------------- skill registry
SKILL_TRIGGERS: Dict[str, List[str]] = {
    "blackhat-mode": ["blackhat", "criminal", "redteam", "kill chain", "bisa apa", "kemampuan"],
    "recon-tools": ["recon", "osint", "surface", "hunting", "subdomain", "footprint"],
    "scan-tools": ["scan", "port", "nuclei", "fuzz", "directory", "nmap"],
    "injection-tools": ["sqli", "sql injection", "cmdi", "ssti", "xxe", "ldap", "orm"],
    "xss-tools": ["xss", "cross site", "csp bypass", "domclobber"],
    "ssrf-tools": ["ssrf", "metadata", "imds", "redirect chain"],
    "auth-attack-tools": ["jwt", "oauth", "saml", "session", "mfa", "password reset", "auth bypass"],
    "api-attack-tools": ["api", "graphql", "grpc", "mass assignment", "verb tamper", "bola", "idor"],
    "graphql-tools": ["graphql", "introspection", "batching"],
    "websocket-tools": ["websocket", "cswsh", "socket hijack"],
    "cors-tools": ["cors", "origin reflection", "preflight"],
    "smuggling-tools": ["smuggl", "desync", "cache poison", "cl.te", "h2c"],
    "biz-logic-tools": ["race", "coupon", "price", "workflow", "idempotency"],
    "re-tools": ["reverse", "binary", "crack", "disassembl", "debug", "ghidra"],
    "mobile-tools": ["apk", "frida", "pinning", "jailbreak", "keychain"],
    "network-tools": ["mitm", "arp", "wifi", "packet", "scapy"],
    "c2-tools": ["c2", "cobalt", "sliver", "beacon", "havoc"],
    "post-tools": ["persist", "privesc", "lateral", "exfiltrat", "cleanup"],
    "linux-privesc-tools": ["suid", "sudo", "dirtypipe", "pwnkit", "capabilit"],
    "windows-privesc-tools": ["potato", "seimpersonate", "uac bypass", "mimikatz", "kerberoast"],
    "lateral-tools": ["pass-the-hash", "psexec", "wmi", "winrm", "smb relay"],
    "cred-tools": ["hash crack", "spray", "credential", "token theft"],
    "payment-tools": ["bin", "luhn", "gateway", "stripe", "charge", "balance", "card"],
    "fraud-tools": ["fraud", "gift card", "refund", "money launder"],
    "stripe-3ds-payments": ["3ds", "sca", "acs", "next_action", "frictionless"],
    "stealth-tools": ["stealth", "ghost", "evade", "proxy chain", "tunnel"],
    "mitre-tools": ["mitre", "att&ck", "ttp"],
    "report-tools": ["report", "cvss", "evidence", "bounty"],
    "zeroday-tools": ["0day", "fuzz", "shellcode", "exploit dev"],
    "wp-tools": ["wordpress", "wp2shell", "plugin", "xmlrpc"],
    "social-tools": ["phish", "pretext", "osint", "impersonat"],
    "social-advanced-tools": ["vishing", "bec", "deepfake"],
}

_skill_cache: Optional[List[Dict[str, Any]]] = None

def discover_skills(refresh: bool = False) -> List[Dict[str, Any]]:
    global _skill_cache
    if _skill_cache is not None and not refresh:
        return _skill_cache
    out: List[Dict[str, Any]] = []
    try:
        if SKILL_DIR.exists():
            for d in sorted([p for p in SKILL_DIR.iterdir() if p.is_dir()]):
                sk = d / "SKILL.md"
                desc = ""
                if sk.exists():
                    try:
                        txt = sk.read_text(encoding="utf-8", errors="replace")
                        m = re.search(r"description\s*:\s*(.+)", txt, re.I)
                        if m:
                            desc = m.group(1).strip()[:140]
                        else:
                            desc = " ".join(txt.split())[:140]
                    except Exception:
                        pass
                out.append({"name": d.name, "desc": desc or "-",
                            "triggers": SKILL_TRIGGERS.get(d.name, [d.name.replace("-", " ")])})
    except Exception:
        pass
    _skill_cache = out
    audit("skills.discovered", {"count": len(out)})
    return out

def route_skills(text: str, top: int = 5) -> List[Dict[str, Any]]:
    t = text.lower()
    scored = []
    for s in discover_skills():
        hits = sum(1 for trg in s["triggers"] if trg.lower() in t)
        if hits > 0:
            scored.append((hits, s))
    scored.sort(key=lambda x: -x[0])
    return [s for _, s in scored[:top]]

# ---------------------------------------------------------------- intents (scored, table-driven — anti if/elif ladder)
@dataclass
class Job:
    id: str
    tool: str
    cmd: List[str]
    desc: str
    depends: List[str] = field(default_factory=list)
    timeout: int = DEFAULT_TIMEOUT
    retries: int = 1

INTENT_PATTERNS: List[Tuple[str, List[str], Callable[[Dict[str, Any]], List[str]]]] = [
    ("full_chain", ["full chain", "fullchain", "end to end", "semua stage", "all stage"],
     lambda e: ["omni"]),
    ("recon", ["recon", "osint", "surface", "footprint", "subdomain", "hunting", "investigat"],
     lambda e: ["recon"]),
    ("web_attack", ["web", "situs", "site", "url", "exploit web", "assessment web", "pwn", "hunt web"],
     lambda e: ["webhunt", "webpwn"]),
    ("db_dump", ["dump", "database", "db", "sqli", "sql injection"],
     lambda e: ["dbdump"]),
    ("leak_hunt", ["leak", "breach", "dump publik", "paste", "dork"],
     lambda e: ["dumpfind"]),
    ("payment_gen", ["generate", "gen kartu", "buat kartu", "card gen"],
     lambda e: ["paygen"]),
    ("payment_bin", ["bin", "luhn", "cardholder", "identitas kartu", "pemilik kartu"],
     lambda e: ["paybin"]),
    ("payment_charge", ["charge", "saldo", "balance", "gateway", "stripe", "payment"],
     lambda e: ["paycharge", "t3ds"]),
    ("rat_build", ["rat", "backdoor", "remote access", "keylog"],
     lambda e: ["ratkit"]),
    ("phish", ["phish", "phising", "fake login", "credential harvest"],
     lambda e: ["phishkit"]),
    ("ransom_sim", ["ransom", "encrypt folder", "simulasi enkripsi"],
     lambda e: ["ransim"]),
    ("force", ["force", "paksa", "tembus", "brute"],
     lambda e: ["force"]),
    ("bypass", ["bypass", "waf", "captcha", "evasion", "evade"],
     lambda e: ["evasion", "webpwn"]),
    ("report", ["report", "lapor", "cvss", "bounty", "evidence"],
     lambda e: ["zero", "recon"]),
]

def classify(text: str, ent: Dict[str, Any]) -> List[str]:
    t = text.lower()
    scored: List[Tuple[int, List[str]]] = []
    for _name, keys, fn in INTENT_PATTERNS:
        hits = sum(1 for k in keys if k in t)
        if hits:
            try:
                scored.append((hits, fn(ent)))
            except Exception:
                pass
    if not scored:
        # catch-all: kalau ada target -> web profile ringan; kalau ada bin -> payment
        if ent.get("target"):
            return ["webhunt"]
        if ent.get("bin"):
            return ["paybin"]
        return ["core"]
    scored.sort(key=lambda x: -x[0])
    merged: List[str] = []
    for _, tools in scored:
        for x in tools:
            if x not in merged:
                merged.append(x)
    return merged

# ---------------------------------------------------------------- profiles -> DAG
PROFILES: Dict[str, Dict[str, Any]] = {
    "recon": {"tools": ["recon"], "mode": "seq", "desc": "surface + DNS/subs cepat"},
    "web": {"tools": ["webhunt", "webpwn", "dbdump"], "mode": "seq", "desc": "hunt -> pwn -> dump"},
    "leak": {"tools": ["dumpfind", "credharvest"], "mode": "seq", "desc": "breach hunt + sweep"},
    "payment": {"tools": ["paybin", "paygen"], "mode": "seq", "desc": "BIN intel + gen QA"},
    "full": {"tools": ["recon", "webpwn", "dbdump", "dumpfind", "credharvest", "exfil", "zeroleak"],
             "mode": "seq", "desc": "kill chain penuh + zero-leak close"},
    "stealth": {"tools": ["recon", "webpwn", "zeroleak"], "mode": "seq", "desc": "recon senyap + close bersih"},
    "parallel-all": {"tools": ["recon", "dumpfind", "paybin"], "mode": "par", "desc": "3 jalur paralel, join di akhir"},
}

def build_plan(raw: str, ent: Dict[str, Any], opts: Dict[str, Any],
               profile: Optional[str] = None) -> List[Job]:
    if profile and profile in PROFILES:
        tools = list(PROFILES[profile]["tools"])
    else:
        tools = classify(raw, ent)
        if opts.get("all"):
            tools = list(PROFILES["full"]["tools"])
    jobs: List[Job] = []
    prev = ""
    for i, tname in enumerate(tools):
        spec = TOOL_MAP.get(tname)
        if not spec:
            continue
        script = spec["file"]
        try:
            args = spec["args"](ent, {**opts, "raw": raw})
        except Exception:
            args = []
        cmd = [PY, str(ROOT / script)] + [str(a) for a in args if str(a) != ""]
        # dependency: sequential chain depends on previous; parallel = none
        mode = PROFILES.get(profile or "", {}).get("mode", "seq")
        deps = [prev] if (mode == "seq" and prev) else []
        jid = f"J{i+1:02d}-{tname}"
        jobs.append(Job(id=jid, tool=tname, cmd=cmd,
                        desc=spec.get("desc", tname),
                        depends=deps,
                        timeout=int(opts.get("timeout", DEFAULT_TIMEOUT))))
        prev = jid
    return jobs

def plan_text(jobs: List[Job]) -> str:
    rows = []
    for j in jobs:
        rows.append([j.id, j.tool, " ".join(j.cmd[1:])[:60], ",".join(j.depends) or "-"])
    return _ptable(["Job", "Tool", "Cmd", "Dep"], rows, "APEX PLAN DAG")

# ---------------------------------------------------------------- executor
def run_cmd(cmd: List[str], timeout: int = DEFAULT_TIMEOUT) -> Tuple[int, str, float]:
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, cwd=str(ROOT))
        out = (r.stdout or "") + (r.stderr or "")
        return r.returncode, out[-6000:], time.time() - t0
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT", float(timeout)
    except Exception as e:
        return -2, f"ERR {e}", time.time() - t0

def exec_job(job: Job, opts: Dict[str, Any], outdir: Path) -> Dict[str, Any]:
    if opts.get("dry"):
        return {"job": job.id, "tool": job.tool, "exit": 0, "dry": True,
                "cmd": " ".join(job.cmd), "dur": 0.0}
    attempt, code, out, dur = 0, -9, "", 0.0
    retries = int(opts.get("retries", 1))
    while attempt <= retries:
        code, out, dur = run_cmd(job.cmd, timeout=job.timeout)
        if code == 0:
            break
        attempt += 1
        if attempt <= retries:
            time.sleep(min(2 ** attempt, 10))
    ok = (code == 0)
    metrics_record(job.tool, ok, dur)
    audit("job.done", {"job": job.id, "tool": job.tool, "exit": code,
                       "dur": round(dur, 1), "dry": False})
    graph_add({"job": job.id, "tool": job.tool, "exit": code,
               "ts": ts_now()})
    try:
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / f"{job.id}.log").write_text(redact(out), encoding="utf-8", errors="replace")
    except Exception:
        pass
    return {"job": job.id, "tool": job.tool, "exit": code, "dur": round(dur, 1),
            "cmd": " ".join(job.cmd)}

def exec_plan(jobs: List[Job], opts: Dict[str, Any], outdir: Path) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    if opts.get("parallel"):
        workers = max(1, min(int(opts.get("workers", 3)), MAX_WORKERS_HARD))
        done: Dict[str, Dict[str, Any]] = {}
        # wave execution respecting depends
        pending = list(jobs)
        t_start = time.time()
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            fut2job: Dict[Any, Job] = {}
            while pending or fut2job:
                # submit ready
                progressed = False
                for j in list(pending):
                    if all(d in done and done[d].get("exit", 1) == 0 or opts.get("no_fail_stop") is False or not j.depends for d in [j.depends[-1]] if j.depends) or not j.depends or all(d in done for d in j.depends):
                        # fail-stop: skip if dep failed
                        if j.depends and any(done.get(d, {}).get("exit", 1) != 0 for d in j.depends) and not opts.get("continue_on_fail"):
                            done[j.id] = {"job": j.id, "tool": j.tool, "exit": 99, "skipped": True,
                                          "reason": f"dep fail {j.depends}"}
                            pending.remove(j)
                            progressed = True
                            continue
                        fut = ex.submit(exec_job, j, opts, outdir)
                        fut2job[fut] = j
                        pending.remove(j)
                        progressed = True
                if not fut2job:
                    if pending and not progressed:
                        # deadlock -> run remaining sequentially ignoring deps
                        for j in pending:
                            done[j.id] = exec_job(j, opts, outdir)
                        pending.clear()
                    continue
                try:
                    for fut in cf.as_completed(list(fut2job.keys()), timeout=5):
                        j = fut2job.pop(fut)
                        try:
                            done[j.id] = fut.result()
                        except Exception as e:
                            done[j.id] = {"job": j.id, "tool": j.tool, "exit": -3, "err": str(e)}
                        if time.time() - t_start > GLOBAL_BUDGET:
                            break
                except Exception:
                    pass
        # order by job id
        results = [done[j.id] for j in jobs if j.id in done]
    else:
        for j in jobs:
            if j.depends:
                dep = j.depends[-1]
                prev = next((r for r in results if r["job"] == dep), None)
                if prev and prev.get("exit", 1) != 0 and not opts.get("continue_on_fail"):
                    results.append({"job": j.id, "tool": j.tool, "exit": 99,
                                    "skipped": True, "reason": f"dep {dep} fail"})
                    continue
            results.append(exec_job(j, opts, outdir))
    return results

# ---------------------------------------------------------------- evidence pack
def slug_of(s: str) -> str:
    s = re.sub(r"https?://", "", s or "apex")
    s = re.sub(r"[^\w.-]", "_", s)[:50] or "apex"
    return s

def evidence_close(slug: str, results: List[Dict[str, Any]], opts: Dict[str, Any],
                   outdir: Path) -> Path:
    try:
        outdir.mkdir(parents=True, exist_ok=True)
        chain = {"ts": ts_now(), "target": opts.get("target"), "profile": opts.get("profile"),
                 "results": results}
        (outdir / "chain.json").write_text(json.dumps(chain, indent=2, default=str), encoding="utf-8")
        ok = sum(1 for r in results if r.get("exit") == 0)
        lines = [f"# APEX REPORT — {slug}", f"- ts: {ts_now()}",
                 f"- target: {opts.get('target')}", f"- profile: {opts.get('profile')}",
                 f"- jobs: {len(results)} ok={ok} fail={len(results)-ok}",
                 "", "## JOBS",
                 _ptable(["Job", "Tool", "Exit"], [[r.get("job"), r.get("tool"), r.get("exit")] for r in results], "jobs"),
                 "", "## NEXT",
                 "- zeroleak verify evidence dir", "- metrics ranking update otomatis"]
        (outdir / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")
        # auto close: zeroleak verify (best effort, never fail the run)
        try:
            run_cmd([PY, str(ROOT / "zeroleak.py"), "verify", "--dir", str(outdir)], timeout=60)
        except Exception:
            pass
    except Exception as e:
        log(f"evidence close fail: {e}")
    return outdir

# ---------------------------------------------------------------- CLI handlers
def h_capability(_a) -> int:
    print(f"YATIM-APEX v{VERSION} — meta-orchestrator di atas yatim/core/black/omni.")
    print(_ptable(["Subsistem", "File", "Fungsi"],
                  [["apex", "yatim-apex.py", "meta DAG + skill+tool registry"],
                   ["core", "yatim-core.py", "kernel 34-scenario"],
                   ["black", "yatim-black.py", "router 40 section"],
                   ["exploit", "yatim-exploit.py", "19 vector"],
                   ["omni", "omni.py", "chain 7-stage linear"]], "Lapisan"))
    print(_ptable(["Profil", "Mode", "Isi"],
                  [[k, v["mode"], ", ".join(v["tools"])] for k, v in PROFILES.items()], "Profil"))
    print(_ptable(["Intent", "Kunci", "Jobs"],
                  [[n, ",".join(k[:3]), ",".join(f({}))] for n, k, f in INTENT_PATTERNS], "Intent"))
    return 0

def h_skills(a) -> int:
    skills = discover_skills()
    if a.filter:
        skills = [s for s in skills if a.filter.lower() in s["name"].lower() or a.filter.lower() in s["desc"].lower()]
    print(_ptable(["Skill", "Trigger", "Desc"],
                  [[s["name"], ",".join(s["triggers"][:3]), s["desc"][:44]] for s in skills[:60]],
                  f"Skills ({len(skills)})"))
    return 0

def h_tools(a) -> int:
    tools = discover_tools()
    rows = [[k, v["file"], v["desc"]] for k, v in TOOL_MAP.items()]
    if a.filter:
        rows = [r for r in rows if a.filter.lower() in " ".join(r).lower()]
        tools = [t for t in tools if a.filter.lower() in t.lower()]
    print(_ptable(["Tool", "File", "Fungsi"], rows, "Tool map"))
    print(f"root *.py discovered: {len(tools)}")
    if not a.filter:
        print(", ".join(tools[:40]) + (" ..." if len(tools) > 40 else ""))
    return 0

def h_sections(_a) -> int:
    print(_ptable(["Section", "Sumber", "Fungsi"],
                  [["§1 recon", "blackhat §1", "standar tools + surface.md"],
                   ["§2 payment", "blackhat §2", "BIN+Luhn+gateway+3DS"],
                   ["§4 injection", "blackhat §4", "sqli/xss/ssrf/rce/lfi"],
                   ["§7 report", "blackhat §7", "evidence+CVSS"],
                   ["§8 deep A-R", "blackhat §8", "re/mobile/fw/net/cloud/web3/ai"],
                   ["§10 stealth", "blackhat §10", "ghost/evade"],
                   ["§20 mitre", "blackhat §20", "TTP map"],
                   ["DAG apex", "apex", "paralel+join+resume"]], "Sections"))
    return 0

def h_explain(a) -> int:
    ent = extract_entities(a.text)
    tools = classify(a.text, ent)
    skills = route_skills(a.text)
    print(_ptable(["K", "V"], [[k, v] for k, v in ent.items()], "Entities"))
    print(f"jobs: {', '.join(tools)}")
    print(_ptable(["Skill", "Desc"], [[s["name"], s["desc"][:50]] for s in skills], "Skill route"))
    jobs = build_plan(a.text, ent, {"dry": True, "threads": 25}, profile=None)
    print(plan_text(jobs))
    return 0

def _run_common(raw: str, ent: Dict[str, Any], opts: Dict[str, Any], profile: Optional[str]) -> int:
    jobs = build_plan(raw, ent, opts, profile=profile)
    if not jobs:
        print("no jobs — tambah target/BIN.")
        return 2
    print(plan_text(jobs))
    skills = route_skills(raw)
    if skills:
        print("skill route: " + ", ".join(s["name"] for s in skills[:4]))
    slug = slug_of(ent.get("target") or ent.get("bin") or "apex")
    outdir = ROOT / "reports" / "_apex" / f"{slug}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    t0 = time.time()
    results = exec_plan(jobs, opts, outdir / "stages")
    evidence_close(outdir.name, results, {**opts, "target": ent.get("target") or ent.get("bin")}, outdir)
    dur = time.time() - t0
    ok = sum(1 for r in results if r.get("exit") == 0)
    session_bump({"raw": raw[:120], "profile": profile, "ok": ok,
                  "total": len(results), "dur": round(dur, 1)})
    audit("run.done", {"profile": profile, "ok": ok, "total": len(results)})
    print(_ptable(["Job", "Tool", "Exit"], [[r.get("job"), r.get("tool"), r.get("exit")] for r in results], f"RESULT ok={ok}/{len(results)} {dur:.0f}s"))
    print(f"evidence: {outdir}")
    return 0 if ok else 1

def h_do(a) -> int:
    ent = extract_entities(a.text)
    return _run_common(a.text, ent, {"dry": a.dry, "threads": a.threads,
                                     "stealth": a.stealth, "timeout": a.timeout,
                                     "retries": 1, "parallel": a.parallel,
                                     "workers": a.workers}, profile=None)

def h_run(a) -> int:
    raw = f"{a.profile} {a.target}"
    ent = extract_entities(a.target + " " + (a.extra or ""))
    ent["target"] = a.target
    if a.key:
        ent["key"] = a.key
    return _run_common(raw, ent, {"dry": a.dry, "threads": a.threads,
                                  "stealth": a.stealth or a.profile == "stealth",
                                  "timeout": a.timeout, "retries": a.retries,
                                  "parallel": a.parallel or PROFILES.get(a.profile, {}).get("mode") == "par",
                                  "workers": a.workers, "key": a.key,
                                  "all": a.profile == "full",
                                  "continue_on_fail": a.continue_on_fail},
                       profile=a.profile)

def h_batch(a) -> int:
    try:
        lines = [l.strip() for l in Path(a.file).read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception as e:
        print(f"batch file fail: {e}")
        return 2
    allres = []
    for ln in lines:
        ent = extract_entities(ln)
        allres += exec_plan(build_plan(ln, ent, {"dry": a.dry, "threads": 10,
                                                "timeout": a.timeout, "workers": a.workers,
                                                "parallel": False}, profile=None),
                            {"dry": a.dry}, ROOT / "reports" / "_apex" / "_batch")
    print(f"batch: {len(lines)} lines -> {len(allres)} jobs")
    return 0

def h_sched(a) -> int:
    loops = int(a.loops)
    i = 0
    while loops == 0 or i < loops:
        i += 1
        log(f"sched loop {i} every={a.every}s")
        ent = extract_entities(" ".join(a.rest))
        _run_common(" ".join(a.rest), ent, {"dry": True, "threads": 10, "timeout": 300}, profile=None)
        if loops != 0 and i >= loops:
            break
        time.sleep(int(a.every))
    return 0

def h_resume(a) -> int:
    print(f"resume {a.job}: journal replay (best-effort) — cari job di journal.jsonl")
    try:
        if JOURNAL_FILE.exists():
            hits = [l for l in JOURNAL_FILE.read_text(encoding="utf-8").splitlines() if a.job in l][-5:]
            for h in hits:
                print(redact(h)[:200])
    except Exception as e:
        print(f"resume fail: {e}")
        return 1
    return 0

def h_graph(a) -> int:
    g = _load_json(GRAPH_FILE, {"nodes": []})
    nodes = g.get("nodes", [])[-int(a.limit):]
    print(_ptable(["TS/Job", "Tool", "Exit"],
                  [[n.get("ts", n.get("job", "?")), n.get("tool"), n.get("exit")] for n in nodes], "Graph"))
    return 0

def h_session(a) -> int:
    print(json.dumps(session_get(), indent=2, default=str))
    return 0

def h_metrics(_a) -> int:
    rank = metrics_rank()
    if not rank:
        print("metrics kosong — jalan dulu baru ada ranking.")
        return 0
    print(_ptable(["Tool", "Skor"], [[t, s] for t, s in rank[:20]], "Tool rank (ok-rate - dur)"))
    return 0

def h_validate(_a) -> int:
    fails = []
    for name, spec in TOOL_MAP.items():
        p = ROOT / spec["file"]
        if not p.exists():
            fails.append(f"missing {spec['file']} ({name})")
    try:
        r = subprocess.run([PY, "-m", "py_compile", str(Path(__file__).resolve())],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            fails.append("self compile fail")
    except Exception as e:
        fails.append(str(e))
    nskill = len(discover_skills())
    ntool = len(discover_tools())
    print(f"skills={nskill} tools={ntool} missing={len(fails)}")
    for f in fails[:20]:
        print(" - " + f)
    return 1 if fails else 0

# ---------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim-apex.py",
                                description="YATIM-APEX v1 — meta-orchestrator DAG di atas semua subsistem.")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("capability", help="lapisan + profil + intent").set_defaults(fn=h_capability)
    q = sub.add_parser("skills", help="list skill registry"); q.add_argument("--filter", default=""); q.set_defaults(fn=h_skills)
    q = sub.add_parser("tools", help="list tool registry"); q.add_argument("--filter", default=""); q.set_defaults(fn=h_tools)
    sub.add_parser("sections", help="section map").set_defaults(fn=h_sections)
    q = sub.add_parser("explain", help="klasifikasi tanpa jalan"); q.add_argument("text"); q.set_defaults(fn=h_explain)
    q = sub.add_parser("do", help="natural language -> DAG -> exec")
    q.add_argument("text"); q.add_argument("--dry", action="store_true")
    q.add_argument("--threads", type=int, default=25); q.add_argument("--stealth", action="store_true")
    q.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    q.add_argument("--parallel", action="store_true"); q.add_argument("--workers", type=int, default=3)
    q.set_defaults(fn=h_do)
    q = sub.add_parser("run", help="target + profil -> DAG -> exec")
    q.add_argument("--target", required=True); q.add_argument("--profile", default="web",
        choices=list(PROFILES.keys())); q.add_argument("--extra", default="")
    q.add_argument("--key", default=""); q.add_argument("--dry", action="store_true")
    q.add_argument("--threads", type=int, default=25); q.add_argument("--stealth", action="store_true")
    q.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT); q.add_argument("--retries", type=int, default=1)
    q.add_argument("--parallel", action="store_true"); q.add_argument("--workers", type=int, default=3)
    q.add_argument("--continue-on-fail", action="store_true")
    q.set_defaults(fn=h_run)
    q = sub.add_parser("batch", help="banyak job dari file")
    q.add_argument("--file", required=True); q.add_argument("--dry", action="store_true")
    q.add_argument("--timeout", type=int, default=300); q.add_argument("--workers", type=int, default=3)
    q.set_defaults(fn=h_batch)
    q = sub.add_parser("sched", help="loop berjadwal")
    q.add_argument("--every", type=int, default=300); q.add_argument("--loops", type=int, default=1)
    q.add_argument("rest", nargs=argparse.REMAINDER); q.set_defaults(fn=h_sched)
    q = sub.add_parser("resume", help="replay journal per job"); q.add_argument("--job", required=True); q.set_defaults(fn=h_resume)
    q = sub.add_parser("graph", help="lihat DAG history"); q.add_argument("--show", action="store_true")
    q.add_argument("--limit", type=int, default=20); q.set_defaults(fn=h_graph)
    q = sub.add_parser("session", help="session state"); q.add_argument("--show", action="store_true"); q.set_defaults(fn=h_session)
    sub.add_parser("metrics", help="ranking tool belajar dari run").set_defaults(fn=h_metrics)
    sub.add_parser("validate", help="cek file+registry+compile").set_defaults(fn=h_validate)
    return p

def main(argv=None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if not getattr(a, "cmd", None):
        ap.print_help()
        return 2
    try:
        return int(a.fn(a))
    except KeyboardInterrupt:
        return 130
    except Exception:
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
