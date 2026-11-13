#!/usr/bin/env python3
"""
depcheck.py — dokter dependensi yatim-full (biner + pip + sumber web).
Cek apa yang ada di PATH / site-packages, laporkan yang hilang dengan
perintah install per OS (windows / linux / mac). Read-only, tanpa install.
Sumber web (crt.sh dkk) tidak perlu install — dicantumkan sebagai tabel.

Usage:
  python depcheck.py
  python depcheck.py --json
  python depcheck.py --filter nuclei
Deps: stdlib only.
"""
from __future__ import annotations
import argparse
import importlib.util as iu
import json
import shutil
import sys

# name, dipakai-oleh, tier, install {win, linux, mac}
PIP = [
    ("requests", "semua tool HTTP", "INTI", "pip install requests", "pip3 install requests", "pip3 install requests"),
    ("urllib3", "recon/webhunt", "INTI", "pip install urllib3", "pip3 install urllib3", "pip3 install urllib3"),
    ("PIL", "yatim-media/captcha OCR", "KERJA", "pip install pillow", "pip3 install pillow", "pip3 install pillow"),
    ("cryptography", "exfil/ransim/zeroleak", "KERJA", "pip install cryptography", "pip3 install cryptography", "pip3 install cryptography"),
    ("curl_cffi", "stripe3ds/TLS-mimicry", "KERJA", "pip install curl_cffi", "pip3 install curl_cffi", "pip3 install curl_cffi"),
    ("impacket", "yatim-ad (AS-REP/kerberoast)", "AD", "pip install impacket", "pip3 install impacket", "pip3 install impacket"),
    ("bloodhound", "yatim-ad ingest", "AD", "pip install bloodhound-python", "pip3 install bloodhound-python", "pip3 install bloodhound-python"),
    ("certipy", "yatim-ad ADCS", "AD", "pip install certipy-ad", "pip3 install certipy-ad", "pip3 install certipy-ad"),
    ("pymysql", "dbdump mysql-direct", "DB", "pip install pymysql", "pip3 install pymysql", "pip3 install pymysql"),
    ("psycopg2", "dbdump pg-direct", "DB", "pip install psycopg2-binary", "pip3 install psycopg2-binary", "pip3 install psycopg2-binary"),
    ("pymongo", "dbdump mongo-direct", "DB", "pip install pymongo", "pip3 install pymongo", "pip3 install pymongo"),
    ("redis", "dbdump redis-direct", "DB", "pip install redis", "pip3 install redis", "pip3 install redis"),
    ("speech_recognition", "recaptcha audio STT", "CAPTCHA", "pip install SpeechRecognition pydub", "pip3 install SpeechRecognition pydub", "pip3 install SpeechRecognition pydub"),
    ("pymem", "trainer game (win)", "GAME", "pip install pymem", "— (Windows saja)", "— (Windows saja)"),
    ("pynput", "ratkit keylog", "RAT", "pip install pynput", "pip3 install pynput", "pip3 install pynput"),
    ("nodriver", "browser_balance", "BROWSER", "pip install nodriver", "pip3 install nodriver", "pip3 install nodriver"),
    ("torpy", "dumpfind .onion", "OPSIONAL", "pip install torpy", "pip3 install torpy", "pip3 install torpy"),
]

# binary, dipakai-oleh, install per OS (kosong = tidak tersedia/lewati)
BIN = [
    ("subfinder", "subs recon (opsional, fallback built-in)", "go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest", "go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest", "go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest"),
    ("httpx", "probe subdomains (opsional)", "go install github.com/projectdiscovery/httpx/cmd/httpx@latest", "go install github.com/projectdiscovery/httpx/cmd/httpx@latest", "go install github.com/projectdiscovery/httpx/cmd/httpx@latest"),
    ("nuclei", "webhunt backend (opsional)", "go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest", "go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest", "go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest"),
    ("katana", "webhunt crawl (opsional)", "go install github.com/projectdiscovery/katana/cmd/katana@latest", "go install github.com/projectdiscovery/katana/cmd/katana@latest", "go install github.com/projectdiscovery/katana/cmd/katana@latest"),
    ("sqlmap", "yatim-force backend", "pip install sqlmap", "pip install sqlmap", "pip install sqlmap"),
    ("dalfox", "yatim-force XSS", "go install github.com/hahwul/dalfox/v2@latest", "go install github.com/hahwul/dalfox/v2@latest", "go install github.com/hahwul/dalfox/v2@latest"),
    ("nmap", "yatim-ad enum", "winget install Nmap.Nmap", "sudo apt install nmap", "brew install nmap"),
    ("nxc", "yatim-ad SMB/LDAP", "pipx install netexec", "pipx install netexec", "pipx install netexec"),
    ("dig", "recon DNS (fallback stdlib)", "winget install ISC.BIND", "sudo apt install dnsutils", "bawaan macOS"),
    ("whois", "recon domain (fallback web)", "opsional — fallback web tersedia", "sudo apt install whois", "bawaan macOS"),
    ("tesseract", "captcha OCR", "winget install UB-Mannheim.TesseractOCR", "sudo apt install tesseract-ocr", "brew install tesseract"),
    ("ffmpeg", "yatim-media v/a", "winget install Gyan.FFmpeg", "sudo apt install ffmpeg", "brew install ffmpeg"),
    ("go", "bangun tool Go di atas", "winget install GoLang.Go", "sudo apt install golang-go", "brew install go"),
    ("opencode", "jalankan sesi agen", "https://opencode.ai (installer web)", "curl -fsSL https://opencode.ai/install | bash", "curl -fsSL https://opencode.ai/install | bash"),
]

WEB = ["crt.sh (CT subdomains)", "OTX AlienVault (passive DNS)",
       "anubis (subdomains)", "rapidDNS", "hackertarget (hostsearch)",
       "bufferover TLS (--deep)", "web.archive.org (wayback)",
       "haveibeenpwned (cek manual, butuh key untuk API)"]


def _table(headers, rows, title=""):
    w = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            w[i] = max(w[i], min(len(c), 52))
    def ln():
        return "+" + "+".join("-" * (x + 2) for x in w) + "+"
    def fr(cells):
        out = []
        for i, c in enumerate(cells):
            c = " ".join(c.split())
            out.append(f" {c[:52].ljust(w[i])} ")
        return "|" + "|".join(out) + "|"
    o = [f"-- {title} --"] if title else []
    o += [ln(), fr(headers), ln()] + [fr(r) for r in rows] + [ln()]
    return "\n".join(o)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="depcheck.py", description="dokter dependensi yatim-full.")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--filter", default="")
    a = ap.parse_args(argv)
    flt = a.filter.lower()
    pip_rows, pip_missing = [], []
    for name, use, tier, iw, il, im in PIP:
        ok = iu.find_spec(name) is not None
        if flt and flt not in (name + use).lower():
            continue
        pip_rows.append({"paket": name, "untuk": use, "tier": tier,
                         "status": "ADA" if ok else "HILANG",
                         "install_win": iw, "install_linux": il, "install_mac": im})
        if not ok:
            pip_missing.append(name)
    bin_rows, bin_missing = [], []
    for name, use, iw, il, im in BIN:
        ok = shutil.which(name) is not None
        if flt and flt not in (name + use).lower():
            continue
        bin_rows.append({"biner": name, "untuk": use, "status": "ADA" if ok else "HILANG",
                         "install_win": iw, "install_linux": il, "install_mac": im})
        if not ok:
            bin_missing.append(name)
    if a.json:
        print(json.dumps({"pip": pip_rows, "bin": bin_rows,
                          "web_tanpa_install": WEB,
                          "hilang_pip": pip_missing, "hilang_bin": bin_missing}, indent=1))
        return 0
    print(_table(["Paket", "Untuk", "Tier", "Status"],
                 [[r["paket"], r["untuk"][:30], r["tier"], r["status"]] for r in pip_rows], "PIP"))
    print(_table(["Biner", "Untuk", "Status"],
                 [[r["biner"], r["untuk"][:38], r["status"]] for r in bin_rows], "BINER"))
    print("-- SUMBER WEB (tanpa install: crt.sh, OTX, anubis, rapidDNS, hackertarget, bufferover, wayback) --")
    if pip_missing or bin_missing:
        print(f"\nHILANG pip: {', '.join(pip_missing) or '-'}")
        print(f"HILANG biner: {', '.join(bin_missing) or '-'}")
        print("Perintah install per OS ada di: python depcheck.py --json")
        print("INTI wajib: requests urllib3. Sisanya opsional — tool fallback otomatis bila tak ada.")
        return 1
    print("\nSemua ADA.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
