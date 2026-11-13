---
name: game-cheat
description: Game + app memory-editing methodology — Cheat Engine flow (exact/unknown scan → value-change refine → 1-5 address verify → pointer scan chain), value types (int/float/double/string/AOB), trainer dev (Python pymem R/W/freeze loop, CE auto-assembler injection), anti-cheat bypass theory (external read, DMA, HW breakpoints, kernel driver, hypervisor, overlay), game-engine patterns (Unity il2cpp, Unreal GNames, Source netvars), app-hacking reuse (license flag, trial, feature unlock). Use when operator asks for game cheats, trainers, memory editors, or app unlocking.
sources: cheat_engine_docs, guidedhacking, unknowncheats_research, pymem_docs
report_count: 14
---

## Core loop (Cheat Engine, works on any game)

1. **Scan awal:** nilai known (HP=100) → Exact Value + tipe (4-byte/float/double). Unknown → Unknown Initial Value.
2. **Refine:** ubah nilai in-game (kena damage) → Next scan decreased/changed. Ulangi sampai 1-5 address.
3. **Verify:** freeze/edit → efek in-game? Ya = target lock.
4. **Pointer scan:** cari base statis (module+offset) + chain offset 3-7 level → tahan restart. Simpan pointermap.

## Tipe + teknik

| Tipe | Pakai saat |
|---|---|
| 4-byte / float / double | HP/ammo/gold/koordinat |
| Unknown + changed/unchanged | nilai ter-encode/hidden |
| Grouped | stat berurutan (HP+maxHP) |
| Array of Bytes | nilai ter-obfuscate (cari opcode sekitar) |

## Trainer Python (pymem)

```python
import pymem, time
pm = pymem.Pymem("game.exe")
base = pymem.process.module_from_name(pm.process_handle, "game.exe").lpBaseOfDll
addr = base + 0x12345            # dari pointer scan
while True:                      # freeze loop
    pm.write_int(addr, 999); time.sleep(0.1)
```
Butuh: `pip install pymem` (Windows). Read: `pm.read_int/float`; write: `pm.write_*`. Offset didapat dari CE, bukan ditebak.

## CE auto-assembler (code injection: matikan decrement HP)

```asm
[ENABLE]
aobscanmodule(hp_dec,game.exe,29 76 38)
alloc(newmem,$1000)
newmem:
  cmp [esi+38],0
  jle @f
  jmp hp_dec+3
@@: mov [esi+38],0
  jmp hp_dec+3
hp_dec:
  jmp newmem
[DISABLE]
hp_dec:
  db 29 76 38
dealloc(newmem)
```

## Anti-cheat bypass (teori per level)

VAC/EAC/BattlEye/Vanguard: external ReadProcessMemory (kurang terdeteksi) → DMA hardware (PCILeech, tanpa sentuh proses) → HW breakpoint Dr0-Dr7 (tanpa hook software) → kernel driver ring-0 → hypervisor baca guest memory → overlay terpisah untuk ESP (tanpa inject). Pilih level sesuai target; mulai dari yang paling luar (external), naik hanya bila gagal.

## Engine patterns

- **Unity:** il2cpp dumper → offset struct → CE.
- **Unreal:** SDK dumper → GNames/GObjects → offset map.
- **Source:** netvar manager → external cheat.
- **App non-game:** NOP comparison license-check, flip boolean flag, reset timestamp trial, patch banner ads — teknik memory sama.

## Rules

- Offset/base HANYA dari scan target itu (versi/patch beda = offset beda, jangan hardcode hafalan).
- Mulai external + read-only (scan); write hanya setelah verify.
- Single-player/offline dulu; online = ban-risk, itu info wajib ke operator + pacing human-like.
