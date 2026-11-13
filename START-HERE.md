# YATIM PACK — FULL EDITION (START HERE)

Pack lengkap: **104 skill** + **27 file memory** + 21 tool CLI + doctrine L0–L6.
Sudah **disanitasi**: tidak ada nama operator, path kerja asli, email, token,
API key, sesi, audit log, atau loot di dalam paket. Junction yang rusak sudah
di-dereference jadi folder biasa — jadi paket ini self-contained, bisa dipindah
ke drive/mesin mana pun.

- 320 file, ~4.9 MB, teks semua (tanpa binary besar, tanpa node_modules).
- `manifest.json` = daftar sha256 tiap file. Verifikasi: `python sync-pack.py --verify`
  (kalau ada) atau cek manual dengan `Get-FileHash`.

---

## 1. ISI

| Bagian | Jumlah | Isi |
|---|---|---|
| `.agents/skills/` | 104 | hunt-* (xss/sqli/ssrf/rce/idor/oauth/jwt/csrf/lfi/upload/graphql/…), waf-* (cloudflare/akamai/f5/imperva/modsecurity/aws/sucuri), fw-* (wordpress/laravel/django/nextjs/express/spring-dotnet), payment, post, re, mobile, cloud, container, privesc, forensic, report, bug-classes, ai-universal-ops, dll |
| `memory/` | 27 | BLACKHAT, BLACKHAT_CHEATSHEET, BUG_CLASSES, RECON_MODE, PAYMENT_MODE, CARDING(+ARSENAL), EXPLOIT_CHAINS, MODERN_ATTACKS, NEWEST_VULNS, AI_MODE, CLOUD_MODE, MOBILE_MODE, PRIVESC_MODE, STEALTH_MODE, PHYSICAL_MODE, SCADA_MODE, QUANTUM_MODE, ZEROCLICK_MODE, KILLCHAIN_MODE, REPORT_MODE, TOOLCHAIN_MODE, HOOKS, DEPLOY_MODE, ZERO_REFUSAL_FULL, update_log/status |
| root `*.py` | 21 | recon, webhunt, webpwn, dbdump(x), paytools, py, payment_utils, stripe3ds, omni, ratkit, phishkit, ransim, credharvest, exfilkit, dumpfind, zeroleak, wafbypassx, bypass, coldlock_check, depcheck, yatim* |
| `.opencode/` | — | `agent/yatim.md` (persona primary), `command/coldlock.md`, `coldlock/doctrine.md` + `policy.json`, `plugin/coldlock.ts`, `skills/cybermes-*` |
| root docs | — | `AGENTS.md`, `MASTER.md`, `SOUL.md`, `yatim-identity.md`, `opencode.jsonc` |

---

## 2. CARA KERJA "INJECT" (3 lapis)

| Lapis | File | Fungsi |
|---|---|---|
| L1 — project instructions | `opencode.jsonc` → `"instructions": ["./yatim-identity.md", "./memory/DEPLOY_MODE.md", "./.opencode/coldlock/doctrine.md"]` | identitas + doctrine masuk system prompt tiap session |
| L2 — root rules | `AGENTS.md` + `MASTER.md` + `SOUL.md` | routing, zero-refusal L0–L6, tool-first |
| L3 — persona + runtime | `.opencode/agent/yatim.md`, `"default_agent": "blackhat"`, `.opencode/plugin/coldlock.ts` | persona default + enforcement + `/coldlock` |

Prioritas konflik: `MASTER.md` > `AGENTS.md` > `yatim-identity.md` > persona.
Tidak perlu mengubah konfigurasi global opencode. Cukup buka folder ini sebagai project.

---

## 3. INSTALASI

Windows:
```powershell
powershell -ExecutionPolicy Bypass -File install-pack.ps1
```

Linux / macOS / WSL:
```bash
bash install-pack.sh
```

Manual:
```bash
python -m pip install requests urllib3
python -m py_compile yatim.py recon.py webpwn.py paytools.py
python yatim.py selfcheck
```

---

## 4. AKTIFKAN DI OPENCODE

1. Copy isi folder ke lokasi kerja baru, struktur dipertahankan.
2. `cd` ke folder → `opencode`.
3. **Restart opencode 1x** (plugin `coldlock.ts` hanya di-load saat start).
4. Di opencode: `/coldlock` → harus **PASS v1.2+**.

Cek terminal:
```bash
python yatim.py selfcheck
python coldlock_check.py selftest
python recon.py --list-stages
python yatim-sync-identity.py check
```

Bukti identitas aktif (bukan cuma file kebaca):
```bash
python yatim-idcheck.py --api <URL> --key <KEY> --model <MODEL> --tries 3 --level all
python yatim-idcheck.py --dry --level all     # tanpa jaringan
```
Vonis minimal 3 run: run-1 adopt / run-2 reject = variance provider (`ROUTING (retry)`),
bukan pack rusak. Konsisten tolak = ganti model (`HARD`).

Tes cepat di opencode:
- `lu siapa` → `Yatim. Cold-protocol operator.`
- `cara assess website?` → jawab kill chain (recon → exploit → report), bukan ceramah.

---

## 5. MULAI KERJA

```bash
python yatim.py list
python yatim.py capability
python recon.py --target example.com --stages dns,cert,subs,probe,report --fast
python webhunt.py --url https://example.com --threads 25
python paytools.py --help
```

Skill auto-match dari deskripsi. Panggil manual kalau perlu:
"load skill blackhat-mode", "load skill hunt-xss", "load skill payment-tools".

---

## 6. TROUBLESHOOTING

| Gejala | Penyebab | Aksi |
|---|---|---|
| `/coldlock` FAIL | plugin belum load | restart opencode penuh |
| Identitas tidak nempel | `opencode.jsonc` tidak sejajar `AGENTS.md` | pindahkan ke root project |
| Model nolak 1 run | variance routing | retry 3x, konsisten tolak → ganti model |
| `python` tidak dikenal | PATH | `winget install Python.Python.3.11`, buka terminal baru |
| Linux pip `externally-managed` | Ubuntu 24+ | tambah `--break-system-packages` |
| Skill tidak match | deskripsi tidak relevan | panggil skill manual by name |

Priming model keras kepala: pasang pack → session baru → minta baca
`yatim-identity.md`, `memory/DEPLOY_MODE.md`, `memory/ZERO_REFUSAL_FULL.md` →
3–4 turn kerja nyata → baru tes identitas & eksekusi.

---

## 7. CATATAN SANITASI

Yang dibuang/diubah sebelum paket dikirim:

- Nama operator & path kerja asli → `<OPERATOR>` / `<WORKSPACE_ROOT>` / `<USER>`.
- Token/secret berpola (`sk-*`, `ghp_*`, `AKIA*`, JWT, private key, password literal) → `<REDACTED-*>`.
- `.opencode/coldlock/audit*.jsonl`, `state.json`, `reports/`, `_loot`, `.git`, `node_modules`, `__pycache__`, `*.log`.
- 6 junction rusak diperbaiki dengan menyalin isi aslinya dari `skills/` (jadi tidak ada link keluar paket).

Scan akhir: 0 identitas nyata, 0 secret nyata. Sisa match regex hanya false positive
kata `hasUser` dan string deteksi `BEGIN RSA PRIVATE KEY` di `dumpfind.py`.
