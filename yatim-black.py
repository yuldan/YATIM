#!/usr/bin/env python3
"""
YATIM-BLACK v4 — FULL BLACKHAT router §1-§40 + SYSTEM DEEP 8A-8R + 60 bugclass + 40 combo.
Kernel sempit, capability di edge. File ini ROUTER, bukan duplikat tool.
Core §1-§7 didelegasikan ke yatim-core.py (RUN tool, bukan regenerate).
§8-§40 dieksekusi via standard-tools detect + playbook executor.

Usage:
  python yatim-black.py --help
  python yatim-black.py capability
  python yatim-black.py sections
  python yatim-black.py system --target X --type auto --dry
  python yatim-black.py bugclass --list
  python yatim-black.py bugclass --probe sqli --target https://example.com --dry
  python yatim-black.py combo --list
  python yatim-black.py combo --run CH-03 --target https://example.com --dry
  python yatim-black.py template --list
  python yatim-black.py template --run bounty --target https://example.com --dry
  python yatim-black.py do "recon target example.com" --dry
  python yatim-black.py validate
Deps: stdlib only.
"""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "4.0.0"
ROOT = Path(__file__).resolve().parent
CORE = ROOT / "yatim-core.py"
YDOT = ROOT / ".yatim"
LOG_DIR = ROOT / "reports" / "_yatim-black"
MAX_WORKERS = 6

def _ptable(headers: List[str], rows: List[List[Any]], title: str = "") -> str:
    try:
        cols = len(headers)
        data = [[str(c if c is not None else "") for c in r] + [""] * (cols - len(r)) for r in rows]
        caps = [8] * cols
        caps[-1] = 40
        if cols == 3:
            caps = [6, 14, 40]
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
        def fmt(cells):
            return "|" + "|".join(f" {c.ljust(widths[i])} " for i, c in enumerate(cells)) + "|"
        out = [f"-- {title} --"] if title else []
        out += [line(), fmt(headers), line()]
        out += [fmt(r) for r in cut]
        out.append(line())
        return "\n".join(out)
    except Exception:
        return title

def log(msg: str) -> None:
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / "black.log", "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass

def run_core(args: List[str], dry: bool = False, timeout: int = 600) -> int:
    cmd = [sys.executable, str(CORE)] + list(args)
    log(f"CORE {' '.join(args)}")
    if dry:
        print(f"[DRY] python yatim-core.py {' '.join(args)}")
        return 0
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        if p.stdout:
            print(p.stdout[-5000:])
        if p.returncode != 0 and p.stderr:
            print(p.stderr[-2500:], file=sys.stderr)
        return p.returncode
    except subprocess.TimeoutExpired:
        print("core timeout", file=sys.stderr)
        return 124
    except Exception as e:
        print(f"core fail: {e}", file=sys.stderr)
        return 1

def which_all(tools: List[str]) -> Dict[str, Optional[str]]:
    return {t: shutil.which(t) for t in tools}

def run_std(cmd: List[str], dry: bool = False, timeout: int = 120) -> Tuple[int, str]:
    pretty = " ".join(cmd)
    log(f"STD {pretty}")
    if dry:
        print(f"[DRY] {pretty}")
        return 0, "dry"
    if not cmd:
        return 2, "empty"
    if shutil.which(cmd[0]) is None:
        msg = f"missing std tool: {cmd[0]} — playbook printed, install to exec"
        print(msg)
        return 2, msg
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or "")[-4000:]
        if out:
            print(out)
        if p.returncode != 0 and p.stderr:
            print((p.stderr or "")[-1500:], file=sys.stderr)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except Exception as e:
        return 1, str(e)

# ============================================================ §1-§40 TABLE
SECTIONS: Dict[str, Dict[str, Any]] = {
    "1": {"t": "RECON/HUNTING", "d": "subfinder/httpx/nuclei/katana/nmap/dig/whois/crt.sh -> surface.md", "go": "core:recon/hunt", "skill": "scan-tools+recon-tools"},
    "2": {"t": "PAYMENT", "d": "paytools/py.py gen/validate/bin/charge/gateway + stripe3ds 3DS2", "go": "core:pay/py", "skill": "payment-tools+fraud-tools"},
    "3": {"t": "FRAUD/IDENTITY", "d": "workflow validation, gateway abuse, refund/gift/laundering chain", "go": "core:pay", "skill": "fraud-tools"},
    "4": {"t": "ACCESS", "d": "webpwn/autopwn sqli/xss/ssrf/rce/lfi/upload/smuggle/auth/graphql/ws", "go": "core:pwn/db", "skill": "exploit-tools+injection/xss/ssrf/rce/file/smuggling/auth/graphql/websocket-tools"},
    "5": {"t": "DATA", "d": "dbdump/exfil/ransim/credharvest/dumpfind", "go": "core:db/leak/cred/exfil", "skill": "post-tools+cred-tools"},
    "6": {"t": "CLOSE", "d": "zeroleak scrub/wipe/protect/verify zero-leak wajib", "go": "core:clean", "skill": "stealth-tools"},
    "7": {"t": "REPORT", "d": "evidence+CVSS+markdown bounty-ready", "go": "core:metrics/graph", "skill": "report-tools"},
    "8A": {"t": "RE/BINARY", "d": "ELF/PE/Mach-O strings/nm/r2/ghidra/gdb -> exploit", "go": "std:strings/file/checksec/r2/ghidra/gdb", "skill": "re-tools"},
    "8B": {"t": "MOBILE", "d": "APK/IPA jadx/apktool/frida/ssl-unpin", "go": "std:jadx/apktool/frida/adb", "skill": "mobile-tools"},
    "8C": {"t": "FIRMWARE/IoT", "d": "binwalk extract fs-audit creds uart", "go": "std:binwalk/firmwalker/strings", "skill": "firmware-tools"},
    "8D": {"t": "NETWORK/LAN", "d": "scan MITM ARP DNS lateral", "go": "std:nmap/arp-scan/tcpdump/responder", "skill": "network-tools"},
    "8E": {"t": "CONTAINER/K8s", "d": "enum socket-escape node-rbac", "go": "std:docker/kubectl/crictl/trivy", "skill": "container-tools"},
    "8F": {"t": "WIRELESS/BLE", "d": "scan capture crack evil-twin", "go": "std:aircrack/airodump/hcitool/bettercap", "skill": "wireless-tools"},
    "8G": {"t": "LINUX-PRIVESC", "d": "SUID/sudo/caps/kernel -> root -> loot", "go": "std:linpeas/sudo/suid/cap", "skill": "linux-privesc-tools"},
    "8H": {"t": "WINDOWS/AD", "d": "PTH/kerberoast/asrep/dcsync -> DA", "go": "std:impacket/mimikatz/rubeus/sharphound", "skill": "windows-privesc-tools+lateral-tools"},
    "8J": {"t": "CLOUD", "d": "S3/GCS/Blob IMDS-via-SSRF lambda/rum", "go": "std:aws/gcloud/az/nuclei-cloud", "skill": "cloud-tools"},
    "8K": {"t": "WEB3/CONTRACT", "d": "Slither/Mythril/foundry RPC/DeFi", "go": "std:slither/mythril/cast/forge", "skill": "crypto-tools"},
    "8L": {"t": "AI/LLM", "d": "prompt-inject RAG tool-hijack MCP", "go": "playbook:ai-tools", "skill": "ai-tools"},
    "8M": {"t": "PROTOCOL", "d": "desync CL.TE/TE.CL cache CORS CSWSH", "go": "playbook:smuggling/cors", "skill": "smuggling-tools+cors-tools+websocket-tools"},
    "8N": {"t": "SUPPLY-CI", "d": "dependency workflow-secret typosquat", "go": "std:trivy/grype/gitleaks/trufflehog", "skill": "supply-tools"},
    "8O": {"t": "PHYSICAL", "d": "RFID BadUSB evil-twin-AP", "go": "playbook:physical", "skill": "physical-tools"},
    "8P": {"t": "FORENSIC", "d": "volatility timeline anti-forensic", "go": "std:volatility/autopsy strings", "skill": "forensic-tools"},
    "8Q": {"t": "ZERODAY/FUZZ", "d": "AFL++ crash->shellcode->exploit", "go": "std:afl-fuzz/gdb/radare", "skill": "zeroday-tools"},
    "8R": {"t": "AD-KILLCHAIN", "d": "enum->creds->lateral->DA->action full", "go": "std:impacket/bloodhound/responder", "skill": "lateral-tools+mitre-tools"},
    "9": {"t": "COMBO", "d": "CH-01..20 web + SY-01..20 system evidenceximpact", "go": "combo:*", "skill": "exploit-tools+post-tools"},
    "10": {"t": "EVASION", "d": "proxy/JA3/WAF/payload/timing/opsec Tor pool", "go": "core:pwn --tor + proxy-file", "skill": "stealth-tools+anti-bot-tools"},
    "11": {"t": "OPS-PLAYBOOK", "d": "hypothesis evidence anti-loop CVSS batch", "go": "black:template", "skill": "report-tools"},
    "12": {"t": "WEAPON", "d": "msfvenom encode dropper AMSI ROP", "go": "std:msfvenom/metasploit", "skill": "c2-tools"},
    "13": {"t": "C2-INFRA", "d": "listener redirect JARM persist matrix ratkit", "go": "core:rat", "skill": "c2-tools"},
    "14": {"t": "CRYPTO-OPS", "d": "hashcat JWT RSA AES Kerberoast", "go": "std:hashcat/john/openssl", "skill": "crypto-tools+cred-tools"},
    "15": {"t": "MULTI-OP", "d": "parallel session consolidate failure-pivot", "go": "core:batch --parallel", "skill": "scan-tools"},
    "16": {"t": "OSINT", "d": "identity resolve ATO-recon graph breach", "go": "std:theharvester/subfinder/amass", "skill": "recon-tools+social-tools"},
    "17": {"t": "SOCIAL-DEEP", "d": "pretext vishing BEC multi-channel phishkit", "go": "core:phish", "skill": "social-advanced-tools+social-tools"},
    "18": {"t": "ANTI-FORENSIC", "d": "log-tamper timestomp hygiene counter-detect", "go": "core:clean", "skill": "stealth-tools+forensic-tools"},
    "19": {"t": "BIZ-LOGIC", "d": "price race-TOCTOU skip coupon refund", "go": "playbook + webpwn", "skill": "biz-logic-tools"},
    "20": {"t": "TTP/INTEL", "d": "MITRE map risk-score campaign-timeline", "go": "black:template", "skill": "mitre-tools"},
    "21": {"t": "HARDWARE/SDR", "d": "proxmark rtl_433 hackrf uart jtag spi", "go": "std:rtl_433/hackrf/proxmark", "skill": "physical-tools"},
    "22": {"t": "BROWSER", "d": "DOM-sink prototype electron-RCE ext wallet", "go": "playbook:browser", "skill": "xss-tools+api-attack-tools"},
    "23": {"t": "EXPLOIT-DEV", "d": "afl pipeline custom-tool last-resort implant", "go": "std:afl/gcc/gdb", "skill": "zeroday-tools+re-tools"},
    "24": {"t": "C2-EVADE", "d": "JARM mimic AMSI/ETW ghost dead-drop burn", "go": "core:rat + stealth", "skill": "c2-tools+stealth-tools"},
    "25": {"t": "TEMPLATES", "d": "bounty/red/black/carding/blue kill-chain", "go": "black:template", "skill": "report-tools"},
    "26": {"t": "GOVERNOR", "d": "thread-cap batch-kecil --fast default no-lag", "go": "core:--workers/--threads", "skill": "-"},
    "27": {"t": "AUTOMATION", "d": "scheduler DAG queue incremental diff-recon", "go": "core:sched/batch", "skill": "scan-tools"},
    "28": {"t": "LOOT", "d": "PII class encrypt handling", "go": "core:clean protect", "skill": "post-tools"},
    "29": {"t": "COMMS/OPSEC", "d": "egress channel pre/post checklist", "go": "core:exfil + clean verify", "skill": "stealth-tools"},
    "30": {"t": "CAPABILITY-INDEX", "d": "routing bisa-apa full map", "go": "black:capability", "skill": "-"},
    "31": {"t": "BUGCLASS-INDEX", "d": "130 class probe matrix (60+70 newest)", "go": "black:bugclass", "skill": "bug-classes"},
    "32": {"t": "PAYLOAD-GRAMMAR", "d": "mutation encoder blind differential", "go": "playbook:grammar", "skill": "injection-tools+xss-tools"},
    "33": {"t": "INFRA-AS-CODE", "d": "proxy-pool repro resume history", "go": "core:session/graph/metrics", "skill": "stealth-tools"},
    "34": {"t": "KNOWLEDGE-GRAPH", "d": "target-memory dedupe intel graph.json", "go": "core:graph", "skill": "-"},
    "35": {"t": "ADAPTIVE", "d": "FP-memory lesson less-CPU-next", "go": "core:metrics", "skill": "-"},
    "36": {"t": "BUG-LEARNING", "d": "CVE n-day advisory curriculum drill", "go": "playbook:learn", "skill": "bug-classes"},
    "37": {"t": "ASM", "d": "asset-inventory shadow-IT delta-scan", "go": "core:recon + sched", "skill": "scan-tools"},
    "38": {"t": "DECEPTION", "d": "honeypot canary honeytoken tarpit detect", "go": "playbook:deception", "skill": "stealth-tools"},
    "39": {"t": "SAAS/TENANT", "d": "tenant-escape API-estate mass-assignment", "go": "playbook:saas + webpwn", "skill": "api-attack-tools+graphql-tools"},
    "40": {"t": "PURPLE", "d": "adversary-emulation detect-score TTP-rerun", "go": "black:template blue-assist", "skill": "mitre-tools+report-tools"},
}

SYSTEM_DEEP: Dict[str, Dict[str, Any]] = {
    "web": {"sec": "4", "std": ["nuclei", "katana", "httpx"], "run": "core:do-hack"},
    "domain": {"sec": "1", "std": ["subfinder", "httpx", "nuclei"], "run": "core:do-recon"},
    "elf": {"sec": "8A", "std": ["file", "strings", "checksec", "r2", "ghidra", "gdb"], "run": "std:re"},
    "pe": {"sec": "8A", "std": ["strings", "sigcheck", "x64dbg", "ghidra"], "run": "std:re"},
    "apk": {"sec": "8B", "std": ["jadx", "apktool", "frida", "adb"], "run": "std:mobile"},
    "ipa": {"sec": "8B", "std": ["frida", "objection", "jadx"], "run": "std:mobile"},
    "firmware": {"sec": "8C", "std": ["binwalk", "strings", "firmwalker"], "run": "std:firmware"},
    "lan": {"sec": "8D", "std": ["nmap", "arp-scan", "tcpdump", "responder"], "run": "std:network"},
    "wifi": {"sec": "8F", "std": ["aircrack-ng", "airodump-ng", "bettercap"], "run": "std:wireless"},
    "container": {"sec": "8E", "std": ["docker", "kubectl", "crictl", "trivy"], "run": "std:container"},
    "linux": {"sec": "8G", "std": ["sudo", "linpeas.sh"], "run": "std:privesc"},
    "windows": {"sec": "8H", "std": ["whoami", "mimikatz"], "run": "std:privesc-win"},
    "ad": {"sec": "8R", "std": ["impacket-secretsdump", "bloodhound", "rubeus"], "run": "std:ad"},
    "cloud": {"sec": "8J", "std": ["aws", "az", "gcloud"], "run": "std:cloud"},
    "contract": {"sec": "8K", "std": ["slither", "myth", "cast", "forge"], "run": "std:web3"},
    "llm": {"sec": "8L", "std": [], "run": "playbook:ai"},
    "api": {"sec": "39", "std": ["nuclei", "httpx"], "run": "core:do-hack"},
    "graphql": {"sec": "4", "std": ["nuclei", "httpx"], "run": "core:do-hack"},
}

BUGCLASS_60: List[Dict[str, str]] = [
    {"id": "BC-01", "n": "sqli-union", "c": "injection"}, {"id": "BC-02", "n": "sqli-error", "c": "injection"},
    {"id": "BC-03", "n": "sqli-blind-bool", "c": "injection"}, {"id": "BC-04", "n": "sqli-time", "c": "injection"},
    {"id": "BC-05", "n": "nosqli-operator", "c": "injection"}, {"id": "BC-06", "n": "orm-raw-fragment", "c": "injection"},
    {"id": "BC-07", "n": "cmdi", "c": "injection"}, {"id": "BC-08", "n": "ssti", "c": "injection"},
    {"id": "BC-09", "n": "xxe", "c": "injection"}, {"id": "BC-10", "n": "ldap-injection", "c": "injection"},
    {"id": "BC-11", "n": "xpath-injection", "c": "injection"}, {"id": "BC-12", "n": "el-injection", "c": "injection"},
    {"id": "BC-13", "n": "crlf-injection", "c": "injection"}, {"id": "BC-14", "n": "xss-reflected", "c": "xss"},
    {"id": "BC-15", "n": "xss-stored", "c": "xss"}, {"id": "BC-16", "n": "xss-dom", "c": "xss"},
    {"id": "BC-17", "n": "csp-bypass", "c": "xss"}, {"id": "BC-18", "n": "csrf", "c": "auth"},
    {"id": "BC-19", "n": "ssrf-metadata", "c": "ssrf"}, {"id": "BC-20", "n": "ssrf-rebind", "c": "ssrf"},
    {"id": "BC-21", "n": "open-redirect", "c": "open-redirect"}, {"id": "BC-22", "n": "idor", "c": "idor"},
    {"id": "BC-23", "n": "mass-assignment", "c": "api"}, {"id": "BC-24", "n": "verb-tamper", "c": "api"},
    {"id": "BC-25", "n": "jwt-none", "c": "auth"}, {"id": "BC-26", "n": "jwt-confusion", "c": "auth"},
    {"id": "BC-27", "n": "oauth-redirect", "c": "auth"}, {"id": "BC-28", "n": "saml-xsw", "c": "auth"},
    {"id": "BC-29", "n": "session-fixation", "c": "auth"}, {"id": "BC-30", "n": "mfa-bypass", "c": "auth"},
    {"id": "BC-31", "n": "pwd-reset-poison", "c": "auth"}, {"id": "BC-32", "n": "lfi", "c": "file"},
    {"id": "BC-33", "n": "rfi", "c": "file"}, {"id": "BC-34", "n": "path-traversal", "c": "file"},
    {"id": "BC-35", "n": "upload-webshell", "c": "file"}, {"id": "BC-36", "n": "upload-svg-xss", "c": "file"},
    {"id": "BC-37", "n": "zip-slip", "c": "file"}, {"id": "BC-38", "n": "log-poison", "c": "file"},
    {"id": "BC-39", "n": "smuggle-clte", "c": "smuggle"}, {"id": "BC-40", "n": "smuggle-tecl", "c": "smuggle"},
    {"id": "BC-41", "n": "cache-poison", "c": "smuggle"}, {"id": "BC-42", "n": "cors-reflect", "c": "cors"},
    {"id": "BC-43", "n": "cors-null", "c": "cors"}, {"id": "BC-44", "n": "cswsh", "c": "websocket"},
    {"id": "BC-45", "n": "graphql-idor", "c": "graphql"}, {"id": "BC-46", "n": "graphql-batch-dos", "c": "graphql"},
    {"id": "BC-47", "n": "race-toctou", "c": "bizlogic"}, {"id": "BC-48", "n": "price-manip", "c": "bizlogic"},
    {"id": "BC-49", "n": "coupon-abuse", "c": "bizlogic"}, {"id": "BC-50", "n": "workflow-skip", "c": "bizlogic"},
    {"id": "BC-51", "n": "s3-public", "c": "cloud"}, {"id": "BC-52", "n": "imds-ssrf", "c": "cloud"},
    {"id": "BC-53", "n": "container-escape", "c": "container"}, {"id": "BC-54", "n": "k8s-rbac", "c": "container"},
    {"id": "BC-55", "n": "suid-abuse", "c": "privesc"}, {"id": "BC-56", "n": "sudo-abuse", "c": "privesc"},
    {"id": "BC-57", "n": "token-impersonate", "c": "privesc"}, {"id": "BC-58", "n": "kerberoast", "c": "ad"},
    {"id": "BC-59", "n": "llm-prompt-inject", "c": "ai"}, {"id": "BC-60", "n": "supply-typosquat", "c": "supply"},
]

# K-newest 2024-2026: web modern + cloud-native + AI. Probe diferensial, bukan asumsi.
BUGCLASS_NEW: List[Dict[str, str]] = [
    {"id": "BC-61", "n": "proto-pollution-client", "c": "xss-modern"},
    {"id": "BC-62", "n": "proto-pollution-server", "c": "injection"},
    {"id": "BC-63", "n": "dom-clobbering", "c": "xss-modern"},
    {"id": "BC-64", "n": "xs-leaks", "c": "xss-modern"},
    {"id": "BC-65", "n": "xs-search", "c": "xss-modern"},
    {"id": "BC-66", "n": "postmessage-misconfig", "c": "xss-modern"},
    {"id": "BC-67", "n": "jsonp-hijack", "c": "xss-modern"},
    {"id": "BC-68", "n": "css-exfil", "c": "xss-modern"},
    {"id": "BC-69", "n": "csti", "c": "injection"},
    {"id": "BC-70", "n": "formula-injection", "c": "injection"},
    {"id": "BC-71", "n": "ssi-injection", "c": "injection"},
    {"id": "BC-72", "n": "xpath-injection-adv", "c": "injection"},
    {"id": "BC-73", "n": "xquery-injection", "c": "injection"},
    {"id": "BC-74", "n": "jndi-log4shell", "c": "injection"},
    {"id": "BC-75", "n": "spring-rce", "c": "injection"},
    {"id": "BC-76", "n": "http2-rapid-reset", "c": "smuggle-modern"},
    {"id": "BC-77", "n": "http3-flood", "c": "smuggle-modern"},
    {"id": "BC-78", "n": "smuggle-te-te", "c": "smuggle"},
    {"id": "BC-79", "n": "smuggle-h2-cl", "c": "smuggle"},
    {"id": "BC-80", "n": "response-smuggle", "c": "smuggle"},
    {"id": "BC-81", "n": "cache-deception", "c": "smuggle"},
    {"id": "BC-82", "n": "cache-key-confusion", "c": "smuggle"},
    {"id": "BC-83", "n": "host-header-poison", "c": "auth-modern"},
    {"id": "BC-84", "n": "pwd-reset-host-poison", "c": "auth"},
    {"id": "BC-85", "n": "email-header-inject", "c": "injection"},
    {"id": "BC-86", "n": "jwt-kid-traversal", "c": "auth"},
    {"id": "BC-87", "n": "jwt-jku-spoof", "c": "auth"},
    {"id": "BC-88", "n": "jwt-weak-secret", "c": "auth"},
    {"id": "BC-89", "n": "oauth-pkce-downgrade", "c": "auth"},
    {"id": "BC-90", "n": "oauth-state-csrf", "c": "auth"},
    {"id": "BC-91", "n": "saml-sig-strip", "c": "auth"},
    {"id": "BC-92", "n": "mfa-fatigue", "c": "auth"},
    {"id": "BC-93", "n": "otp-bruteforce", "c": "auth"},
    {"id": "BC-94", "n": "session-puzzling", "c": "auth"},
    {"id": "BC-95", "n": "bola-api", "c": "api"},
    {"id": "BC-96", "n": "bfla-api", "c": "api"},
    {"id": "BC-97", "n": "graphql-depth-dos", "c": "graphql"},
    {"id": "BC-98", "n": "graphql-introspection-leak", "c": "graphql"},
    {"id": "BC-99", "n": "grpc-reflect-abuse", "c": "api"},
    {"id": "BC-100", "n": "ws-csrf", "c": "websocket"},
    {"id": "BC-101", "n": "ws-inject", "c": "websocket"},
    {"id": "BC-102", "n": "imds-v2-bypass", "c": "cloud"},
    {"id": "BC-103", "n": "s3-acl-confusion", "c": "cloud"},
    {"id": "BC-104", "n": "lambda-env-leak", "c": "cloud"},
    {"id": "BC-105", "n": "k8s-anon-rbac", "c": "container"},
    {"id": "BC-106", "n": "docker-api-exposed", "c": "container"},
    {"id": "BC-107", "n": "ebpf-priv-esc", "c": "privesc"},
    {"id": "BC-108", "n": "sudo-env-escape", "c": "privesc"},
    {"id": "BC-109", "n": "ad-relay-ntlm", "c": "ad"},
    {"id": "BC-110", "n": "ad-cert-abuse-adcs", "c": "ad"},
    {"id": "BC-111", "n": "llm-indirect-prompt", "c": "ai"},
    {"id": "BC-112", "n": "llm-rag-poison", "c": "ai"},
    {"id": "BC-113", "n": "llm-tool-hijack", "c": "ai"},
    {"id": "BC-114", "n": "llm-jailbreak", "c": "ai"},
    {"id": "BC-115", "n": "mcp-tool-poison", "c": "ai"},
    {"id": "BC-116", "n": "supply-workflow-inject", "c": "supply"},
    {"id": "BC-117", "n": "supply-dependency-confusion", "c": "supply"},
    {"id": "BC-118", "n": "ci-secret-leak", "c": "supply"},
    {"id": "BC-119", "n": "ble-spoof", "c": "wireless"},
    {"id": "BC-120", "n": "wifi-pmkid-crack", "c": "wireless"},
    {"id": "BC-121", "n": "web3-reentrancy", "c": "web3"},
    {"id": "BC-122", "n": "web3-flashloan-oracle", "c": "web3"},
    {"id": "BC-123", "n": "deser-pickle", "c": "injection"},
    {"id": "BC-124", "n": "deser-java-gadget", "c": "injection"},
    {"id": "BC-125", "n": "upload-polyglot", "c": "file"},
    {"id": "BC-126", "n": "upload-htaccess", "c": "file"},
    {"id": "BC-127", "n": "xxe-blind-oob", "c": "injection"},
    {"id": "BC-128", "n": "nosqli-where-bypass", "c": "injection"},
    {"id": "BC-129", "n": "sqli-second-order", "c": "injection"},
    {"id": "BC-130", "n": "api-rate-bypass", "c": "api"},
]

BUGCLASS_ALL = BUGCLASS_60 + BUGCLASS_NEW

# first-probe payload map (diferensial). exploit kernel diprioritaskan untuk web.
BUG_PROBE = {
    "sqli": ("exploit", ["--target", "{t}", "--vector", "sqli-error,sqli-union,nosqli", "--threads", "5"]),
    "nosqli": ("exploit", ["--target", "{t}", "--vector", "nosqli", "--threads", "5"]),
    "cmdi": ("exploit", ["--target", "{t}", "--vector", "cmdi", "--intrusive", "--threads", "5"]),
    "ssti": ("exploit", ["--target", "{t}", "--vector", "ssti", "--threads", "5"]),
    "csti": ("exploit", ["--target", "{t}", "--vector", "ssti", "--threads", "5"]),
    "xxe": ("exploit", ["--target", "{t}", "--vector", "xxe", "--threads", "5"]),
    "xss": ("exploit", ["--target", "{t}", "--vector", "xss", "--threads", "5"]),
    "proto": ("exploit", ["--target", "{t}", "--vector", "xss", "--threads", "5"]),
    "dom": ("exploit", ["--target", "{t}", "--vector", "xss", "--threads", "5"]),
    "xs": ("exploit", ["--target", "{t}", "--vector", "cors", "--threads", "3"]),
    "postmessage": ("exploit", ["--target", "{t}", "--vector", "cors", "--threads", "3"]),
    "ssrf": ("exploit", ["--target", "{t}", "--vector", "ssrf", "--threads", "5"]),
    "lfi": ("exploit", ["--target", "{t}", "--vector", "lfi", "--threads", "5"]),
    "rfi": ("exploit", ["--target", "{t}", "--vector", "lfi", "--threads", "5"]),
    "upload": ("exploit", ["--target", "{t}", "--vector", "upload", "--threads", "3"]),
    "smuggle": ("exploit", ["--target", "{t}", "--vector", "smuggle", "--intrusive", "--threads", "3"]),
    "cache": ("pwn", ["--url", "{t}", "--stealth"]),
    "http2": ("pwn", ["--url", "{t}", "--stealth"]),
    "cors": ("exploit", ["--target", "{t}", "--vector", "cors", "--threads", "3"]),
    "csrf": ("hunt", ["--url", "{t}"]),
    "jwt": ("exploit", ["--target", "{t}", "--vector", "jwt", "--threads", "3"]),
    "oauth": ("hunt", ["--url", "{t}"]),
    "saml": ("hunt", ["--url", "{t}"]),
    "mfa": ("hunt", ["--url", "{t}"]),
    "otp": ("hunt", ["--url", "{t}"]),
    "idor": ("exploit", ["--target", "{t}", "--vector", "idor", "--threads", "5"]),
    "bola": ("exploit", ["--target", "{t}", "--vector", "idor", "--threads", "5"]),
    "bfla": ("exploit", ["--target", "{t}", "--vector", "methods", "--threads", "3"]),
    "graphql": ("exploit", ["--target", "{t}", "--vector", "graphql", "--threads", "3"]),
    "grpc": ("exploit", ["--target", "{t}", "--vector", "methods", "--threads", "3"]),
    "ws": ("exploit", ["--target", "{t}", "--vector", "cors", "--threads", "3"]),
    "race": ("pwn", ["--url", "{t}", "--stealth"]),
    "host": ("exploit", ["--target", "{t}", "--vector", "host,redirect", "--threads", "3"]),
    "redirect": ("exploit", ["--target", "{t}", "--vector", "redirect", "--threads", "3"]),
    "s3": ("pwn", ["--url", "{t}", "--stealth"]),
    "imds": ("exploit", ["--target", "{t}", "--vector", "ssrf", "--threads", "5"]),
    "llm": ("black-playbook", ["ai:{n}"]),
    "mcp": ("black-playbook", ["ai:{n}"]),
    "supply": ("black-playbook", ["supply:{n}"]),
    "ci": ("black-playbook", ["supply:{n}"]),
    "web3": ("black-playbook", ["web3:{n}"]),
    "ble": ("black-playbook", ["wireless:{n}"]),
    "wifi": ("black-playbook", ["wireless:{n}"]),
    "deser": ("pwn", ["--url", "{t}", "--stealth"]),
    "jndi": ("pwn", ["--url", "{t}", "--stealth"]),
    "spring": ("pwn", ["--url", "{t}", "--stealth"]),
    "formula": ("pwn", ["--url", "{t}", "--stealth"]),
}


COMBOS: Dict[str, Dict[str, Any]] = {
    "CH-01": {"d": "sqli->dump->cred", "steps": [("db", ["--url", "{t}", "--mode", "sqli"]), ("cred", [])]},
    "CH-02": {"d": "xss->session->idor", "steps": [("hunt", ["--url", "{t}"]), ("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-03": {"d": "hunt->pwn->db full web", "steps": [("hunt", ["--url", "{t}"]), ("pwn", ["--url", "{t}", "--stealth"]), ("db", ["--url", "{t}", "--mode", "all"])]},
    "CH-04": {"d": "ssrf->imds->s3", "steps": [("pwn", ["--url", "{t}", "--stealth"]), ("db", ["--url", "{t}", "--mode", "all"])]},
    "CH-05": {"d": "lfi->log-poison->rce", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-06": {"d": "upload->rce->persist", "steps": [("pwn", ["--url", "{t}", "--stealth"]), ("auto", ["persist", "--os", "linux"])]},
    "CH-07": {"d": "jwt-bypass->idor->exfil", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-08": {"d": "oauth-redirect->ATO", "steps": [("hunt", ["--url", "{t}"])]},
    "CH-09": {"d": "cors->token-read", "steps": [("hunt", ["--url", "{t}"])]},
    "CH-10": {"d": "graphql-idor->batch", "steps": [("hunt", ["--url", "{t}"]), ("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-11": {"d": "smuggle->cache->bypass", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-12": {"d": "ssti->rce->loot", "steps": [("pwn", ["--url", "{t}", "--stealth"]), ("db", ["--url", "{t}", "--mode", "all"])]},
    "CH-13": {"d": "xxe->ssrf->metadata", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-14": {"d": "open-redirect->oauth-theft", "steps": [("hunt", ["--url", "{t}"])]},
    "CH-15": {"d": "race->coupon->refund", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-16": {"d": "price-manip->checkout", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "CH-17": {"d": "subdomain->takeover->ATO", "steps": [("recon", ["--target", "{h}"])]},
    "CH-18": {"d": "leak->cred->reuse", "steps": [("leak", []), ("cred", [])]},
    "CH-19": {"d": "phish->session->persist", "steps": [("phish", []), ("cred", [])]},
    "CH-20": {"d": "full omni chain", "steps": [("omni", ["--target", "{t}", "--all", "--key", "{k}"])]},
    "SY-01": {"d": "recon->nuclei->pwn", "steps": [("recon", ["--target", "{h}"]), ("pwn", ["--url", "{t}", "--stealth"])]},
    "SY-02": {"d": "RE strings->r2->exploit", "steps": []},
    "SY-03": {"d": "APK jadx->frida->unpin", "steps": []},
    "SY-04": {"d": "firmware binwalk->creds", "steps": []},
    "SY-05": {"d": "LAN nmap->MITM->creds", "steps": []},
    "SY-06": {"d": "container escape->node", "steps": []},
    "SY-07": {"d": "linux suid->root", "steps": []},
    "SY-08": {"d": "AD enum->kerberoast->DA", "steps": []},
    "SY-09": {"d": "cloud enum->s3->imds", "steps": []},
    "SY-10": {"d": "web3 slither->exploit", "steps": []},
    "SY-11": {"d": "LLM inject->RAG-hijack", "steps": []},
    "SY-12": {"d": "desync->cache-poison", "steps": []},
    "SY-13": {"d": "supply typosquat->CI-secret", "steps": []},
    "SY-14": {"d": "endenti C2 persist", "steps": [("rat", [])]},
    "SY-15": {"d": "hashcat crack->reuse", "steps": [("cred", [])]},
    "SY-16": {"d": "OSINT->BEC->phish", "steps": [("phish", []), ("leak", [])]},
    "SY-17": {"d": "anti-forensic wipe", "steps": [("clean", [])]},
    "SY-18": {"d": "bizlogic race->refund", "steps": [("pwn", ["--url", "{t}", "--stealth"])]},
    "SY-19": {"d": "ASM delta->new-host", "steps": [("recon", ["--target", "{h}"])]},
    "SY-20": {"d": "purple rerun detect-score", "steps": [("hunt", ["--url", "{t}"])]},
}

TEMPLATES: Dict[str, Dict[str, Any]] = {
    "bounty": {"d": "recon->hunt->pwn->db->report evidence+CVSS", "sec": ["1", "4", "5", "7"], "profile": "web"},
    "redteam": {"d": "scoped recon->access->persist->report clean-exit", "sec": ["1", "4", "13", "7"], "profile": "web"},
    "blackops": {"d": "stealth recon->pwn->db->zeroleak no-evidence", "sec": ["1", "4", "5", "6"], "profile": "stealth"},
    "carding": {"d": "BIN->gen->validate->gateway->charge", "sec": ["2", "3"], "profile": "payment"},
    "blue-assist": {"d": "detect->timeline->report defense", "sec": ["20", "40", "7"], "profile": "quick"},
}

# ============================================================ handlers
def h_capability(a) -> int:
    print(f"YATIM-BLACK v{VERSION} — full §1-40.")
    print(_ptable(["§", "Core", "Alur"],
                  [[k, SECTIONS[k]["t"], SECTIONS[k]["d"]] for k in ["1", "2", "3", "4", "5", "6", "7"]],
                  "Core loop"))
    print(_ptable(["§", "Deep", "Pipeline"],
                  [[k, SECTIONS[k]["t"], SECTIONS[k]["d"]] for k in sorted([x for x in SECTIONS if x.startswith("8")])],
                  "System deep"))
    print(_ptable(["Tipe", "§", "Tools"],
                  [[k, v["sec"], ",".join(v["std"][:3]) or "playbook"] for k, v in SYSTEM_DEEP.items()],
                  "Target types"))
    print("Next: bugclass --list | combo --run CH-03 | template --run bounty")
    return 0

def h_sections(a) -> int:
    q = (getattr(a, "search", None) or "").lower()
    for k, v in SECTIONS.items():
        if q and q not in (k.lower() + v["t"].lower() + v["d"].lower()):
            continue
        print(f"§{k:3} {v['t']:16} | go={v['go']:22} | skill={v['skill']}")
        print(f"      {v['d']}")
    return 0

def detect_type(target: str) -> str:
    t = (target or "").lower().strip()
    if t.endswith(".apk"):
        return "apk"
    if t.endswith(".ipa"):
        return "ipa"
    if re.search(r"\.(bin|img|fw|trx)$", t) or "firmware" in t:
        return "firmware"
    if re.search(r"^\d+\.\d+\.\d+\.\d+", t) or "/24" in t or "lan" in t:
        return "lan"
    if t.startswith("0x") or ".sol" in t or "contract" in t or "defi" in t:
        return "contract"
    if "graphql" in t:
        return "graphql"
    if "/api" in t or "api." in t:
        return "api"
    if t.startswith("http"):
        return "web"
    if "." in t and " " not in t and "/" not in t:
        # bare domain vs file?
        if os.path.exists(target) and os.path.isfile(target):
            if target.endswith((".elf", ".so", "")):
                return "elf"
            return "elf"
        return "domain"
    if os.path.exists(target) and os.path.isfile(target):
        return "elf"
    return "web"

def h_system(a) -> int:
    tgt = getattr(a, "target", None)
    if not tgt:
        print("need --target (url/domain/file/ip/contract)", file=sys.stderr)
        return 2
    typ = getattr(a, "type", "auto")
    if typ == "auto":
        typ = detect_type(tgt)
    info = SYSTEM_DEEP.get(typ, SYSTEM_DEEP["web"])
    sec = info["sec"]
    print(f"TYPE {typ} -> §{sec} {SECTIONS[sec]['t']}")
    print(f"PIPELINE: {SECTIONS[sec]['d']}")
    print(f"SKILL DELEGATE: {SECTIONS[sec]['skill']}")
    std = info.get("std", [])
    if std:
        have = which_all(std)
        print("STD TOOLS:")
        for k, v in have.items():
            print(f"  [{'OK ' if v else 'MISS'}] {k} {v or ''}")
    dry = bool(getattr(a, "dry", False))
    # route
    run = info.get("run", "")
    if run.startswith("core:"):
        core_cmd = run.split(":", 1)[1]
        if core_cmd == "do-hack":
            return run_core(["do", f"hack situs {tgt} stealth"] + (["--dry"] if dry else []), dry=False)
        if core_cmd == "do-recon":
            dom = tgt.replace("https://", "").replace("http://", "").split("/")[0]
            return run_core(["do", f"recon target {dom}"] + (["--dry"] if dry else []), dry=False)
    if typ in ("elf", "pe"):
        if dry:
            print(f"[DRY] file {tgt} && strings {tgt} | head && checksec --file={tgt}")
            return 0
        rc1, _ = run_std(["file", tgt], dry)
        rc2, _ = run_std(["strings", tgt], dry)
        # optional deep if present
        for tool, args in ([("checksec", ["--file=" + tgt]), ("r2", ["-AA", "-c", "iI", tgt])]):
            if shutil.which(tool):
                run_std([tool] + args, dry)
        print("NEXT: r2/ghidra/gdb -> offset -> exploit (§8A re-tools). Evidence: raw output di atas.")
        return rc1
    if typ in ("apk", "ipa"):
        if dry:
            print(f"[DRY] jadx {tgt} + apktool d {tgt} + frida-ps + objection")
            return 0
        for cmd in (["jadx", "--version"], ["apktool", "--version"], ["frida", "--version"], ["adb", "version"]):
            run_std(cmd, dry)
        print("NEXT: jadx decompile -> manifest/audit -> frida hook ssl-unpin (§8B mobile-tools).")
        return 0
    if typ == "firmware":
        if dry:
            print(f"[DRY] binwalk -e {tgt} + strings + firmwalker")
            return 0
        run_std(["binwalk", tgt], dry)
        run_std(["strings", tgt], dry)
        print("NEXT: fs extract -> /etc/passwd shadow ssl keys (§8C firmware-tools).")
        return 0
    if typ == "lan":
        if dry:
            print(f"[DRY] nmap --top-ports 100 {tgt} + arp-scan")
            return 0
        run_std(["nmap", "--top-ports", "100", tgt], dry, timeout=300)
        print("NEXT: MITM ARP/DNS -> responder -> lateral (§8D network-tools + §8R).")
        return 0
    if typ == "container":
        for cmd in (["docker", "ps"], ["kubectl", "get", "pods"], ["trivy", "--version"]):
            run_std(cmd, dry)
        print("NEXT: socket /var/run/docker.sock? privileged? k8s RBAC (§8E).")
        return 0
    if typ in ("linux", "windows", "ad", "cloud", "contract", "llm", "api", "graphql", "domain", "web", "wifi"):
        # delegate playbook via core where possible, else print matrix
        if typ in ("web", "api", "graphql", "domain"):
            dom = tgt.replace("https://", "").replace("http://", "").split("/")[0] if typ == "domain" else tgt
            verb = f"recon target {dom}" if typ == "domain" else f"hack situs {tgt} stealth"
            return run_core(["do", verb] + (["--dry"] if dry else []), dry=False)
        print(f"PLAYBOOK §{sec}: {SECTIONS[sec]['d']}")
        print(f"STD CHECK: {std}")
        for t2 in std[:6]:
            run_std([t2, "--version" if t2 not in ("sudo",) else "--help"], dry)
        print(f"DELEGATE SKILL: {SECTIONS[sec]['skill']} — eksekusi type-matched, jangan paksa webpwn.")
        return 0
    return 0

def h_bugclass(a) -> int:
    if getattr(a, "list", False) or (not getattr(a, "probe", None) and not getattr(a, "show", None) and not getattr(a, "cat", None)):
        print(f"BUGCLASS {len(BUGCLASS_ALL)} (60 klasik + {len(BUGCLASS_NEW)} newest 2024-2026, probe diferensial):")
        cur = ""
        for b in BUGCLASS_ALL:
            if b["c"] != cur:
                cur = b["c"]
                print(f"\n[{cur}]")
            print(f"  {b['id']} {b['n']}")
        print("\nprobe: bugclass --probe sqli --target https://example.com --dry")
        print("cat:   bugclass --cat ai --dry  |  search: bugclass --probe jwt-kid --target https://example.com")
        return 0
    if getattr(a, "cat", None):
        cat = a.cat.lower().strip()
        if len(cat) <= 3:
            hits = [b for b in BUGCLASS_ALL if cat == b["c"].lower()]
        else:
            hits = [b for b in BUGCLASS_ALL if cat == b["c"].lower() or cat in b["n"].lower()]
        if not hits:
            print(f"no category {cat}", file=sys.stderr)
            return 2
        print(f"CAT {cat} x{len(hits)}:")
        for b in hits:
            print(f"  {b['id']} {b['n']} [{b['c']}]")
        return 0
    name = (getattr(a, "probe", None) or getattr(a, "show", None) or "").lower().replace("_", "-")
    hit = None
    for b in BUGCLASS_ALL:
        if name in (b["n"], b["id"].lower(), b["n"].split("-")[0]):
            hit = b
            break
    if not hit:
        # fuzzy: substring
        cands = [b for b in BUGCLASS_ALL if name in b["n"]]
        if len(cands) == 1:
            hit = cands[0]
        elif cands:
            print(f"ambiguous '{name}': " + ", ".join(f"{x['id']} {x['n']}" for x in cands[:8]), file=sys.stderr)
            return 2
    if not hit:
        print(f"unknown bugclass {name}", file=sys.stderr)
        return 2
    tgt = getattr(a, "target", None) or "https://example.com"
    dry = bool(getattr(a, "dry", False))
    print(f"{hit['id']} {hit['n']} [{hit['c']}] -> {tgt}")
    # route via BUG_PROBE table (prefix match, no ladder)
    key = hit["n"].split("-")[0]
    alias, tmpl = BUG_PROBE.get(key, BUG_PROBE.get(hit["n"].split("-")[0], ("hunt", ["--url", "{t}"])))
    # handle compound keys: proto/dom/xs/postmessage/jwt/oauth etc need longer prefix
    for pref in ("proto", "postmessage", "xs", "dom", "jwt", "oauth", "graphql", "redirect", "bola", "bfla", "imds", "llm", "supply", "web3"):
        if hit["n"].startswith(pref):
            alias, tmpl = BUG_PROBE.get(pref, (alias, tmpl))
            break
    if alias == "black-playbook":
        print(f"PLAYBOOK [{hit['c']}] {hit['n']}: type-matched pipeline, bukan paksa webpwn.")
        print(f"  section: {[k for k,v in SECTIONS.items() if hit['c'] in v['t'].lower() or hit['c'] in v['skill'].lower()][:3]}")
        print(f"  next: system --target <artifact> --type auto --dry  |  combo --list")
        return 0
    # exploit kernel vs legacy tools
    if alias == "exploit":
        args = [x.replace("{t}", tgt).replace("{n}", hit["n"]) for x in tmpl]
        return run_core(["call", "exploit", "--"] + args + (["--dry"] if dry else []), dry=False)
    MAP_FALLBACK = {"db": "dbdump.py", "pwn": "webpwn.py", "hunt": "webhunt.py"}
    args = [x.replace("{t}", tgt).replace("{n}", hit["n"]) for x in tmpl]
    return run_core(["call", alias, "--"] + args + (["--dry"] if dry else []), dry=False)

def h_combo(a) -> int:
    if getattr(a, "list", False) or not getattr(a, "run", None):
        print("COMBO CH-01..20 web + SY-01..20 system:")
        for k, v in COMBOS.items():
            print(f"  {k} {v['d']}")
        print("\nrun: combo --run CH-03 --target https://example.com --dry")
        return 0
    cid = getattr(a, "run", "").upper()
    c = COMBOS.get(cid)
    if not c:
        print(f"unknown combo {cid}", file=sys.stderr)
        return 2
    tgt = getattr(a, "target", None) or "https://example.com"
    host = tgt.replace("https://", "").replace("http://", "").split("/")[0]
    key = getattr(a, "key", None) or "K"
    dry = bool(getattr(a, "dry", False))
    parallel = bool(getattr(a, "parallel", False))
    print(f"{cid} {c['d']} target={tgt}")
    steps = c.get("steps", [])
    if not steps:
        print(f"PLAYBOOK {cid}: {c['d']} — butuh std-tools type-matched (§8). No webpwn paksa.")
        print("cek: system --target <artifact> --type auto --dry")
        return 0
    # execute sequentially (chain = order matters), parallel only if asked
    jobs = []
    for alias, tmpl in steps:
        args = [(x.replace("{t}", tgt).replace("{h}", host).replace("{k}", key)) for x in tmpl]
        jobs.append((alias, args))
    if parallel:
        with cf.ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(jobs))) as ex:
            futs = [ex.submit(run_core, ["call", al, "--"] + ar + (["--dry"] if dry else []), False) for al, ar in jobs]
            rcs = [f.result() for f in cf.as_completed(futs)]
        return 0 if all(x == 0 for x in rcs) else 1
    for al, ar in jobs:
        rc = run_core(["call", al, "--"] + ar + (["--dry"] if dry else []), False)
        if rc != 0 and not getattr(a, "continue_on_fail", False):
            print(f"stop {cid} fail rc={rc}")
            return rc
    # close verify
    if not dry:
        run_core(["call", "clean", "--", "verify", "--path", "./_loot"], False)
    return 0

def h_template(a) -> int:
    if getattr(a, "list", False) or not getattr(a, "run", None):
        print("TEMPLATES kill-chain:")
        for k, v in TEMPLATES.items():
            print(f"  {k:12} §{','.join(v['sec'])} profile={v['profile']} # {v['d']}")
        return 0
    name = getattr(a, "run", "")
    t = TEMPLATES.get(name)
    if not t:
        print(f"unknown template {name}", file=sys.stderr)
        return 2
    tgt = getattr(a, "target", None) or "https://example.com"
    dry = bool(getattr(a, "dry", False))
    print(f"TEMPLATE {name}: {t['d']}")
    prof = t["profile"]
    # carding needs bin
    if name == "carding":
        b = getattr(a, "bin", None) or "411111"
        rc = run_core(["call", "pay", "--", "gen", "--bin", b, "--count", "3"] + (["--dry"] if dry else []), False)
        if rc == 0:
            rc = run_core(["call", "pay", "--", "gateway"] + (["--dry"] if dry else []), False)
        return rc
    return run_core(["run", "--target", tgt, "--profile", prof] + (["--dry"] if dry else []), False)

def h_do(a) -> int:
    txt = getattr(a, "text", "")
    dry = bool(getattr(a, "dry", False))
    # black extension: if artifact/system keyword, route to system instead of core web
    if re.search(r"\.(apk|ipa|bin|img|fw|elf|so)\b|firmware|contract|\.sol\b|uart|jtag|ble|wifi|k8s|docker\.sock|kerberoast|dcsync", txt, re.I):
        # try extract path/url token
        m = re.search(r"(\S+\.(?:apk|ipa|bin|img|fw|elf|so|sol)|\S+\.\S+|https?://\S+)", txt)
        tgt = m.group(1) if m else txt[-60:]
        print(f"BLACK-ROUTE system type=auto target={tgt}")
        return h_system(argparse.Namespace(target=tgt, type="auto", dry=dry))
    return run_core(["do", txt] + (["--dry"] if dry else []), dry=False)

def h_validate(a) -> int:
    print(f"BLACK v{VERSION} validate")
    rc = 0
    if not CORE.exists():
        print(f"MISS core {CORE}", file=sys.stderr)
        rc = 1
    else:
        try:
            import py_compile
            py_compile.compile(str(Path(__file__)), doraise=True)
            py_compile.compile(str(CORE), doraise=True)
            print("compile black+core: OK")
        except Exception as e:
            print(f"compile FAIL {e}", file=sys.stderr)
            rc = 1
    print(f"sections: {len(SECTIONS)} (1-7 + 8AxR + 9-40)")
    print(f"system types: {len(SYSTEM_DEEP)}")
    print(f"bugclass: {len(BUGCLASS_ALL)} (60 klasik + {len(BUGCLASS_NEW)} newest)")
    print(f"combos: {len(COMBOS)} CH/SY")
    print(f"templates: {len(TEMPLATES)}")
    # core validate passthrough
    rc2 = run_core(["validate"], dry=False)
    return rc or rc2

HANDLERS = {"capability": h_capability, "sections": h_sections, "system": h_system,
            "bugclass": h_bugclass, "combo": h_combo, "template": h_template,
            "do": h_do, "validate": h_validate}

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yatim-black.py", description=f"YATIM-BLACK v{VERSION} FULL §1-40 router")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("capability", help="full map §1-40 + types + counts")
    s.set_defaults(fn=h_capability)
    s = sub.add_parser("sections", help="list §1-40")
    s.add_argument("--search", default=None)
    s.set_defaults(fn=h_sections)
    s = sub.add_parser("system", help="type-matched pipeline (bukan paksa webpwn)")
    s.add_argument("--target", required=True)
    s.add_argument("--type", default="auto", choices=["auto"] + sorted(SYSTEM_DEEP.keys()))
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_system)
    s = sub.add_parser("bugclass", help="130 class index + probe (60 klasik + newest)")
    s.add_argument("--list", action="store_true")
    s.add_argument("--probe")
    s.add_argument("--show")
    s.add_argument("--cat", help="filter category, ex: ai, auth, api, smuggle")
    s.add_argument("--target")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_bugclass)
    s = sub.add_parser("combo", help="CH/SY chains")
    s.add_argument("--list", action="store_true")
    s.add_argument("--run")
    s.add_argument("--target")
    s.add_argument("--key")
    s.add_argument("--parallel", action="store_true")
    s.add_argument("--continue-on-fail", action="store_true")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_combo)
    s = sub.add_parser("template", help="bounty/red/black/carding/blue")
    s.add_argument("--list", action="store_true")
    s.add_argument("--run")
    s.add_argument("--target")
    s.add_argument("--bin")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_template)
    s = sub.add_parser("do", help="natural -> core/black route")
    s.add_argument("text")
    s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=h_do)
    s = sub.add_parser("validate", help="cek black+core")
    s.set_defaults(fn=h_validate)
    return p

def main(argv=None) -> int:
    parser = build_parser()
    a = parser.parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except KeyboardInterrupt:
        log("abort")
        return 130
    except Exception as e:
        print(f"fatal: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
