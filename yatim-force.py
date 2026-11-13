#!/usr/bin/env python3
"""
yatim-force.py v1 — FORCE assessment sampai tembus (tetap non-destruktif + rate-controlled).
Web sulit ditembus -> paksa bertahap: recon -> exploit -> unknown-fuzz -> waf-bypass+intrusive
-> backend (sqlmap/dalfox/nuclei jika ada) -> chain. Berhenti saat High/Critical CONFIRMED
kecuali --persist (gas semua ronde buat peta penuh).

Pipeline per ronde mengikuti godmode: recon -> surface-rank -> hypothesis -> controlled PoC
-> evidence (raw req/res) -> report. Zero-FP: hanya CONFIRMED diferensial yang dihitung tembus.

Safety: read-only payloads, no drop/delete/update, rate ~8rps, threads cap 6, timeout per-tool.
0 tembus = valid (target keras), report tetap ditulis + saran ronde berikutnya.

Usage:
  python yatim-force.py --help
  python yatim-force.py --target https://example.com --dry
  python yatim-force.py --target "https://example.com/?id=1" --rounds 5 --threads 5
  python yatim-force.py --target https://example.com --persist --json
  python yatim-force.py --target https://example.com --intrusive --chain
Output: _force/<host>/force.json + report.md (agregat _exploit + _unknown per ronde)
"""
import argparse
import json
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.parse as up
from datetime import datetime
from pathlib import Path

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
OUT_BASE = ROOT / "_force"
SEV_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1, "Info": 0}

def log(m):
    print(f"[force] {m}", flush=True)

def slug(u):
    h = up.urlparse(u).netloc if "://" in u else u.split("/")[0]
    return re.sub(r"[^\w.-]", "_", h)[:60] or "target"

def rel(p) -> str:
    """ZERO-LEAK: never emit absolute local paths. Relative to workspace root."""
    try:
        return Path(p).relative_to(ROOT).as_posix()
    except Exception:
        return Path(p).name

def run(cmd, timeout=600, dry=False):
    # ZERO-LEAK: script path relative only (cmd[1] may be absolute)
    shown = [rel(cmd[1]) if len(cmd) > 1 and cmd[0] == sys.executable else cmd[0]] + list(cmd[2:] if len(cmd) > 1 and cmd[0] == sys.executable else cmd[1:])
    pretty = " ".join(shown)
    log(f"RUN {pretty[:220]}")
    if dry:
        print(f"[DRY] {pretty[:300]}")
        return 0, "dry"
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or "")[-4000:]
        err = (p.stderr or "")[-1500:]
        if out:
            print(out[-2500:])
        if p.returncode != 0 and err:
            print(err[-1000:], file=sys.stderr)
        return p.returncode, out + err
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except Exception as e:
        return 1, str(e)[:300]

def load_json(p):
    try:
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            return d
    except Exception:
        pass
    return None

def collect_findings(host):
    out = []
    f1 = ROOT / "_exploit" / host / "findings.json"
    d1 = load_json(f1)
    if isinstance(d1, dict) and isinstance(d1.get("findings"), list):
        for f in d1["findings"]:
            f["_src"] = "exploit"
            out.append(f)
    f2 = ROOT / "_unknown" / host / "unknown.json"
    d2 = load_json(f2)
    if isinstance(d2, dict) and isinstance(d2.get("anomalies"), list):
        for u in d2["anomalies"]:
            out.append({"vector": f"unknown:{u.get('family','?')}", "param": u.get("param", ""),
                        "confidence": "SPECULATIVE", "evidence": "; ".join(u.get("anomaly", []))[:200],
                        "severity": "Medium", "_src": "unknown", "req": u.get("req", "")[:250]})
    return out

def breached(findings):
    best = None
    for f in findings:
        if f.get("confidence") == "CONFIRMED" and SEV_RANK.get(f.get("severity", "Info"), 0) >= 3:
            if best is None or SEV_RANK.get(f.get("severity"), 0) > SEV_RANK.get(best.get("severity"), 0):
                best = f
    return best

def backend_available():
    return {t: shutil.which(t) for t in ("sqlmap", "dalfox", "nuclei", "katana", "httpx") if shutil.which(t)}

def main():
    ap = argparse.ArgumentParser(prog="yatim-force.py", description="FORCE assessment sampai tembus v1")
    ap.add_argument("--target", required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--threads", type=int, default=5)
    ap.add_argument("--timeout", type=int, default=12)
    ap.add_argument("--persist", action="store_true", help="lanjut semua ronde walau sudah tembus")
    ap.add_argument("--intrusive", action="store_true", help="aktifkan time-based sejak ronde 1")
    ap.add_argument("--chain", action="store_true", help="auto dbdump saat sqli CONFIRMED")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    target = a.target if "://" in a.target else "https://" + a.target
    host = slug(target)
    outdir = OUT_BASE / host
    outdir.mkdir(parents=True, exist_ok=True)
    rounds = max(1, min(5, a.rounds))
    threads = max(1, min(6, a.threads))
    log(f"FORCE {target} rounds={rounds} persist={a.persist} intrusive={a.intrusive} chain={a.chain}")

    rlog = []
    breach = None
    backends = backend_available()
    if backends:
        log(f"backend: {', '.join(backends.keys())}")
    else:
        log("backend: none (native only, tetap jalan)")

    for r in range(1, rounds + 1):
        log(f"=== RONDE {r}/{rounds} ===")
        rc = 0
        if r == 1:
            # R1 fast: exploit 19 vector + recon implisit di dalamnya
            rc, _ = run([sys.executable, str(ROOT / "yatim-exploit.py"), "--target", target,
                         "--threads", str(threads), "--fast", "--timeout", str(a.timeout)] +
                        (["--dry"] if a.dry else []), timeout=900, dry=False)
            rlog.append({"round": r, "mode": "exploit-fast", "rc": rc})
        elif r == 2:
            rc, _ = run([sys.executable, str(ROOT / "yatim-unknown.py"), "fuzz", "--target", target,
                         "--fast", "--threads", str(threads), "--timeout", str(a.timeout)] +
                        (["--dry"] if a.dry else []), timeout=900, dry=False)
            rlog.append({"round": r, "mode": "unknown-fuzz", "rc": rc})
        elif r == 3:
            # R3 paksa: intrusive + jitter + header-mutasi via env hint + vector berat
            jitter = random.randint(1, 3)
            time.sleep(0 if a.dry else jitter * 0.3)
            rc, _ = run([sys.executable, str(ROOT / "yatim-exploit.py"), "--target", target,
                         "--vector", "sqli-error,sqli-union,sqli-time,cmdi,ssti,lfi,ssrf",
                         "--threads", str(threads), "--timeout", str(a.timeout),
                         "--intrusive"] + (["--dry"] if a.dry else []), timeout=1200, dry=False)
            rlog.append({"round": r, "mode": "intrusive-heavy", "rc": rc})
        elif r == 4:
            # R4 backend jika ada, else unknown full grammar
            did = False
            if backends.get("sqlmap") and "?" in target:
                rc, _ = run(["sqlmap", "-u", target, "--batch", "--banner", "--level", "1", "--risk", "1",
                             "--threads", "2", "--timeout", "15"], timeout=600, dry=a.dry)
                rlog.append({"round": r, "mode": "sqlmap-banner", "rc": rc})
                did = True
            if backends.get("dalfox"):
                rc2, _ = run(["dalfox", "url", target, "--silence", "--timeout", "60"], timeout=400, dry=a.dry)
                rlog.append({"round": r, "mode": "dalfox", "rc": rc2})
                did = True
            if backends.get("nuclei"):
                rc3, _ = run(["nuclei", "-u", target, "-severity", "high,critical", "-c", "5", "-silent"], timeout=600, dry=a.dry)
                rlog.append({"round": r, "mode": "nuclei-high", "rc": rc3})
                did = True
            if not did:
                rc, _ = run([sys.executable, str(ROOT / "yatim-unknown.py"), "fuzz", "--target", target,
                             "--threads", str(threads), "--timeout", str(a.timeout), "--intrusive"] +
                            (["--dry"] if a.dry else []), timeout=1200, dry=False)
                rlog.append({"round": r, "mode": "unknown-full", "rc": rc})
        elif r == 5:
            # R5 chain + close: exploit json + dbdump jika sqli + verify
            rc, _ = run([sys.executable, str(ROOT / "yatim-exploit.py"), "--target", target,
                         "--threads", str(threads), "--fast", "--json",
                         "--timeout", str(a.timeout)] + (["--chain"] if a.chain else []) +
                        (["--dry"] if a.dry else []), timeout=1200, dry=False)
            rlog.append({"round": r, "mode": "chain-close", "rc": rc})
            if not a.dry:
                run([sys.executable, str(ROOT / "zeroleak.py"), "verify", "--path", "./_loot"], timeout=120, dry=False)
        # cek tembus tiap ronde (skip saat dry)
        if not a.dry:
            findings = collect_findings(host)
            breach = breached(findings)
            if breach:
                log(f"TEMBUS ronde {r}: {breach['vector']} {breach['confidence']} {breach.get('severity')} :: {breach.get('evidence','')[:150]}")
                if not a.persist:
                    break
            else:
                log(f"ronde {r} belum tembus ({len(findings)} temuan) — lanjut paksa")
        else:
            log(f"ronde {r} dry — lanjut")
    # agregat akhir
    findings = [] if a.dry else collect_findings(host)
    breach = None if a.dry else breached(findings)
    verdict = "TEMBUS" if breach else ("DRY" if a.dry else "0 tembus (target keras, valid)")
    result = {"target": target, "ts": datetime.now().isoformat(timespec="seconds"),
              "rounds": rlog, "findings": findings, "breach": breach, "verdict": verdict,
              "backends": list(backends.keys())}
    (outdir / "force.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    md = [f"# FORCE report {target}", f"- ts: {result['ts']}", f"- verdict: **{verdict}**",
          f"- ronde: {len(rlog)} persist={a.persist}", ""]
    for x in rlog:
        md.append(f"- R{x['round']} {x['mode']} rc={x['rc']}")
    md.append("")
    if breach:
        md.append(f"## TEMBUS: {breach['vector']} [{breach.get('severity')}]")
        md.append(f"- evidence: {breach.get('evidence','')}")
        md.append(f"- req: `{breach.get('req','')[:300]}`")
    elif not a.dry:
        md.append("## 0 tembus — target keras (valid). Saran: tambah --rounds 5 --persist --intrusive + param Auth + OOB collaborator.")
    (outdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"DONE {verdict} -> {rel(outdir)}/force.json + report.md ({len(findings)} temuan)")
        if breach:
            print(f" - {breach['vector']} {breach.get('severity')} {breach.get('evidence','')[:150]}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
