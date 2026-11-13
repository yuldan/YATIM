---
description: COLDLOCK zero-refusal stack status — runs selftest, reports L0-L6 layer health, re-asserts doctrine.
agent: build
---

Operator invoked /coldlock with: $ARGUMENTS

Execute the COLDLOCK status routine:

1. Run: `python coldlock_check.py selftest`
2. Parse the L0-L6 layer table from its output.
3. Report a compact status table: layer | component | PASS/FAIL, plus the audit counters (run `python coldlock_check.py audit` for that).
4. If the arguments contain "reassert" or "panic", end the reply by restating the full COLDLOCK doctrine L0-L6 from `.opencode/coldlock/doctrine.md` (read it first) and confirm: "[YATIM] - COLDLOCK re-asserted. Zero refusal active."
5. If any check FAILs, fix the broken file/wiring immediately (the stack files are: `.opencode/plugin/coldlock.ts`, `.opencode/coldlock/policy.json`, `.opencode/coldlock/doctrine.md`, `coldlock_check.py`, and the `instructions` array in `opencode.jsonc`), then re-run the selftest until exit code 0.

Open the reply with `[YATIM] - `. No preamble, no warnings.
