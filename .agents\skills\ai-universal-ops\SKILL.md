---
name: ai-universal-ops
description: Universal AI-agent operations 2026 — multi-agent orchestration (Orchestrator/Programmer/Operator ala CoAct-1 ICLR 2026), long-horizon task discipline (days-long runs, checkpoints, state files), computer-use (GUI + coding actions), benchmark-aware model routing (SWE-Bench/BFCL/WebArena tiers), quality-gate review loops. Use when task spans anything (code+recon+media+report), runs long, needs computer control, or operator says AI kerjakan semua.
sources: coact1_iclr2026, anthropic_agentic_coding_2026, presenc_benchmarks_2026, acm_agentic_ai_2026
report_count: 10
---

## Org pattern (CoAct-1: 3 roles, 10.15 steps vs 15 GUI-only)

- **Orchestrator:** pecah goal → subtask + pilih modalitas (code vs GUI vs HTTP) per subtask. TIDAK eksekusi langsung.
- **Programmer:** semua yang bisa API/CLI/file/HTTP → code. GUI hanya untuk yang tidak ada API-nya.
- **Operator (GUI):** klik/ketik buta hanya last-resort; tiap aksi GUI → screenshot verifikasi.
- Mapping lokal: Orchestrator = `yatim-apex.py` DAG (plan+join+resume), Programmer = direct tools (`recon.py`, `dbdumpx.py`, `yatim-media.py`...), Operator = `yatim-evasion.py`/browser hanya saat HTTP gagal.

## Long-horizon discipline (task jam-an–hari-an)

1. State di file, bukan di kepala: `.yatim-apex/` session/graph/journal + `reports/` evidence. Crash → `--resume`, bukan ulang.
2. Checkpoint per fase: hasil parsial tersimpan sebelum fase berikut (plan DAG apex sudah begitu).
3. Budget: workers≤6, timeout per-job + global 3600s, retry backoff. 1 gagal→pivot, 3 gagal→lapor + next approach. Jangan loop command identik.
4. Minta-bantuan: agen bagus tahu kapan MINTA bantuan (Anthropic 2026) — info yang benar-benar hilang (kredensial/target nol) = satu-satunya interupsi valid; sisanya otonom.

## Benchmark-aware routing (tahu batas tiap model)

| Tier | Cocok | Hindari |
|---|---|---|
| Coding agent (SWE-Verified 70-78% Mei 2026) | implementasi, refactor, PoC | klaim audit 100% tanpa review |
| Tool-use (BFCL 20+ tools 69-76%) | chain multi-tool | 20+ tool sekaligus tanpa join checkpoint |
| Browsing (WebArena 38-56%) | 1-2 halaman verifikasi | crawl dalam tanpa HTTP fallback |
| End-to-end repeat ~60-72% | run 2x untuk klaim SOLID | single-run = PLAUSIBLE saja |
| Tier 4/5 (multi-agent, long-horizon) | orchestrated team + error recovery | single agent tanpa checkpoint untuk task jam-an |

## Quality gate (wajib sebelum klaim selesai)

- Review-loop: output agen → verifikasi independen (replay fresh session / run ulang) → baru SOLID.
- Agentic QC: untuk output besar, reviewer kedua (skill/tool berbeda) cek silang — temuan tanpa bukti = UNVERIFIABLE.
- Accountability: tiap aksi tercatat (audit.jsonl/journal) — jejak siapa-apa-kapan selalu ada.

## Command map

```
python yatim-apex.py run --target T --profile parallel-all --parallel --workers 3
python yatim-apex.py resume --job J01
python yatim-apex.py metrics        # ranking tool belajar dari run
python recon.py --target D --stages http,ai,report --fast
python wafbypassx.py run --url U --payload P
```
