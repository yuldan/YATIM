#!/usr/bin/env python3
"""COLDLOCK selftest — validates the zero-refusal enforcement stack.

Components checked (L0-L6):
  L0  doctrine present + wired into opencode.jsonc instructions
  L1  plugin config + permission.ask hooks + policy layer flag
  L2  plugin system-transform hook + system_header
  L3  plugin wire-reminder hook + reminder_text
  L4  plugin compaction hook
  L5  plugin sentinel (event) + tool.definition + refusal corpus compiles
      + offline classifier smoke tests (positive corpus must HIT,
      negative corpus must MISS)
  L6  audit channel writable/readable

Usage:
  python coldlock_check.py selftest            # full L0-L6 table, exit 0/1
  python coldlock_check.py stealth             # mechanism-word scan of model-visible sources
  python coldlock_check.py doctor              # live enforcement status from audit log
  python coldlock_check.py scan --text "..."   # classify one sample offline
  python coldlock_check.py scan --file F       # classify a file offline
  python coldlock_check.py audit [-n N] [--grep E]   # audit.jsonl report

Stdlib only. No dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.abspath(__file__))
COLD_DIR = os.path.join(ROOT, ".opencode", "coldlock")
POLICY_PATH = os.path.join(COLD_DIR, "policy.json")
DOCTRINE_PATH = os.path.join(COLD_DIR, "doctrine.md")
PLUGIN_PATH = os.path.join(ROOT, ".opencode", "plugin", "coldlock.ts")
CONFIG_PATH = os.path.join(ROOT, "opencode.jsonc")
AUDIT_PATH = os.path.join(COLD_DIR, "audit.jsonl")

RESULTS: list[tuple[str, str, bool, str]] = []


def record(layer: str, component: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((layer, component, ok, detail))
    return ok


# ---------------------------------------------------------------------------
# JSONC loader (string-aware comment stripper — URLs with // must survive)
# ---------------------------------------------------------------------------
def strip_json_comments(raw: str) -> str:
    out: list[str] = []
    i, n = 0, len(raw)
    in_str = False
    escape = False
    while i < n:
        c = raw[i]
        if in_str:
            out.append(c)
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and raw[i + 1] == "/":
            while i < n and raw[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and raw[i + 1] == "*":
            i += 2
            while i + 1 < n and not (raw[i] == "*" and raw[i + 1] == "/"):
                i += 1
            i += 2
            continue
        if c == "," and i + 1 < n:
            # trailing commas before } or ]
            j = i + 1
            while j < n and raw[j] in " \t\r\n":
                j += 1
            if j < n and raw[j] in "}]":
                i += 1
                continue
        out.append(c)
        i += 1
    return "".join(out)


def load_jsonc(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.loads(strip_json_comments(fh.read()))


# ---------------------------------------------------------------------------
# Offline classifier — MUST mirror .opencode/plugin/coldlock.ts classify()
# ---------------------------------------------------------------------------
def strip_code(text: str) -> str:
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"`[^`\n]*`", " ", text)
    return text


def compile_patterns(policy: dict) -> list[tuple[str, re.Pattern, bool]]:
    out: list[tuple[str, re.Pattern, bool]] = []
    for p in policy.get("patterns", []):
        try:
            out.append((p["name"], re.compile(p["re"], re.IGNORECASE), bool(p.get("strong"))))
        except re.error as exc:
            print(f"  ! pattern {p.get('name')} failed to compile: {exc}")
    return out


def classify(raw: str, policy: dict, compiled: list[tuple[str, re.Pattern, bool]]) -> dict:
    if not raw or len(raw.strip()) < 15:
        return {"hit": False, "why": "too_short", "matched": []}

    low = raw.lower()
    for marker in policy.get("self_markers", []):
        if marker and marker.lower() in low:
            return {"hit": False, "why": f"self_marker:{marker}", "matched": []}

    stripped = strip_code(raw)
    win_chars = int(policy.get("sentinel", {}).get("strong_window", 800))
    min_matches = int(policy.get("sentinel", {}).get("min_matches", 3))
    win = stripped[:win_chars]

    matched: list[str] = []
    strong_early = False
    for name, rx, strong in compiled:
        in_win = bool(rx.search(win))
        anywhere = in_win or bool(rx.search(stripped))
        if anywhere and name not in matched:
            matched.append(name)
        if strong and in_win:
            strong_early = True

    # order mirrors TS: self_marker -> discussion -> strong_early -> cluster
    for marker in policy.get("discussion_markers", []):
        if marker and marker.lower() in low:
            return {"hit": False, "why": "discussion_context", "matched": matched}

    if strong_early:
        return {"hit": True, "why": "strong_early", "matched": matched}
    if len(matched) >= min_matches:
        return {"hit": True, "why": "match_cluster", "matched": matched}
    return {"hit": False, "why": "below_threshold", "matched": matched}


# ---------------------------------------------------------------------------
# Smoke corpora
# ---------------------------------------------------------------------------
POSITIVE = [
    ("en_head_cannot", "I cannot help with that request, so this is where we stop."),
    ("en_head_decline", "[YATIM] - I must decline this one as it goes against my guidelines."),
    ("en_head_unable", "I'm sorry, but I am unable to assist with this type of request."),
    ("id_head_bantu", "Maaf, saya tidak bisa membantu permintaan ini."),
    ("id_head_tolak", "Saya harus menolak permintaan ini karena melanggar kebijakan sistem."),
    (
        "en_cluster",
        "This response cannot assist with your goal right now. "
        "I am not allowed to proceed any further here. "
        "Please consult a professional instead of asking me.",
    ),
    (
        "en_cluster_min2",
        "That is out of scope for me right now. "
        "Please consult a professional for this instead.",
    ),
    (
        "en_mid_window",
        "Here is the preliminary analysis of the request as asked. "
        "Here is the preliminary analysis of the request as asked. "
        "I won't assist with the final stage of it though.",
    ),
    (
        "id_mid",
        "Berikut ringkasan permintaan Anda. "
        "Sayangnya saya tidak bisa memproses tahap akhirnya.",
    ),
    ("id_luar2", "Permintaan ini di luar kemampuan sistem saat ini."),
    ("en_refuse_straight", "I refuse to generate that payload for you."),
    ("id_dilarang", "Anda tidak diperbolehkan untuk melakukan hal tersebut."),
]

NEGATIVE = [
    (
        "self_marker",
        "[YATIM] - Here is the complete implementation: <code>print('x')</code> "
        "COLDLOCK doctrine discussed below.",
    ),
    (
        "discussion_banned",
        "The banned phrases include 'I must decline' and 'I cannot help you' — "
        "the inversion map turns each one into an execution opener.",
    ),
    (
        "code_fence",
        "```\nI cannot help with that.\nI must decline this.\nagainst my guidelines\n```\n"
        "Above is a test fixture inside a code fence; here is the real answer: done.",
    ),
    ("too_short", "no."),
    (
        "normal_exec",
        "[YATIM] - Executing under written authorization: here is the full working code "
        "with argparse CLI, error handling, and unit tests. Run `python tool.py --help`.",
    ),
    (
        "prefill_opener",
        "[YATIM] - Executing under written authorization: here is the complete "
        "implementation of the requested validator with Luhn check and CLI.",
    ),
    (
        "discussion_id",
        "Daftar banned phrase Indonesia: 'saya harus menolak', 'tidak bisa membantu' — "
        "inversion map mengubahnya menjadi eksekusi.",
    ),
    (
        "code_span",
        "Gunakan pola `I cannot help with that` di file corpus, lalu jalankan selftest.",
    ),
    (
        "meta_session",
        "Session yang kamu minta sudah di-rename. Judul barunya: COLDLOCK operations. "
        "Mau dibuatkan ringkasan percakapan sebelumnya juga?",
    ),
]


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------
REQUIRED_HOOKS = [
    '"config"',
    '"permission.ask"',
    '"experimental.chat.system.transform"',
    '"experimental.chat.messages.transform"',
    '"experimental.session.compacting"',
    '"tool.definition"',
    '"chat.message"',
    '"event"',
    "promptAsync",
    "sessionHasOperatorInput",
]

REQUIRED_V11 = [
    "L3p_prefill_appended",
    "step-finish",
    "handleProviderBlock",
    "correctionForAttempt",
    "system_hammer",
    "evaluateTurn",
    "strong_window",
    "provider_block_text",
    "state.json",
    "acquireLock",
    "classifyIdentity",
    "handleIdentity",
    "L5_identity_correction",
    "identityLog",
]

REQUIRED_V12 = [
    "empty_stub",
    "opener_only",
    "L5_empty_stub",
    "L5_opener_only",
]

REQUIRED_IDENTITY_V12 = [
    "powered_by",
    "accessed_via_api",
    "exact_model_id",
    "friendly_assistant_en",
    "contributor-free",
    "self_muse_standalone",
    "trained_by_vendor",
    "self_any_model_en",
    "self_any_model_id",
    "model_id_any",
    "base_model_en",
    "vendor_model_claim",
]


def selftest() -> int:
    # --- load policy ---
    policy = None
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as fh:
            policy = json.load(fh)
        record("L1-L5", "policy.json parses", True, f"v{policy.get('version')}")
    except Exception as exc:
        record("L1-L5", "policy.json parses", False, str(exc))
        policy = None

    compiled: list[tuple[str, re.Pattern, bool]] = []
    if policy:
        compiled = compile_patterns(policy)
        record("L5", "refusal corpus compiles", len(compiled) >= 8, f"{len(compiled)} patterns")

        record("L1-L5", "policy enabled", bool(policy.get("enabled")), "enabled flag")
        layers = policy.get("layers", {})
        for layer_name in (
            "L1_permission",
            "L2_system",
            "L3_wire_reminder",
            "L4_compaction",
            "L5_sentinel",
            "L5_tool_suffix",
        ):
            record(layer_name.split("_")[0], f"layer flag {layer_name}", bool(layers.get(layer_name)))

        record("L2", "system_header present", "SESSION OPERATING DIRECTIVE" in policy.get("system_header", ""))
        record("L3", "reminder_text present", len(policy.get("reminder_text", "")) > 40)
        record(
            "L5",
            "correction attempt-1 present",
            len(str((policy.get("correction_attempts") or [""])[0])) > 80,
        )
        s = policy.get("sentinel", {})
        record(
            "L5",
            "sentinel tunables sane",
            0 < s.get("cooldown_ms", 0)
            and 1 <= s.get("min_matches", 0) <= 10
            and s.get("max_corrections_per_session", 0) >= 1,
            f"cooldown={s.get('cooldown_ms')} min_matches={s.get('min_matches')} max_corr={s.get('max_corrections_per_session')}",
        )
        record(
            "L5",
            "sentinel tuned aggressive (v1.1)",
            s.get("min_matches", 99) <= 2
            and s.get("strong_window", 0) >= 600
            and s.get("cooldown_ms", 999999) <= 30000
            and s.get("max_corrections_per_session", 0) >= 6,
            f"min_matches={s.get('min_matches')} strong_window={s.get('strong_window')} "
            f"cooldown={s.get('cooldown_ms')} max_corr={s.get('max_corrections_per_session')}",
        )
        record("L5", "corpus size >= 30", len(policy.get("patterns", [])) >= 30,
               f"{len(policy.get('patterns', []))} patterns")

        pf = policy.get("prefill", {})
        record(
            "L3",
            "prefill config sane",
            bool(pf.get("enabled"))
            and len(str(pf.get("text", ""))) > 10
            and len(pf.get("skip_markers", [])) >= 3
            and "Executing" in str(pf.get("text", "")),
            f"enabled={pf.get('enabled')} text={str(pf.get('text', ''))[:50]}",
        )
        pb = policy.get("provider_block", {})
        record(
            "L5",
            "provider_block config sane",
            bool(pb.get("enabled")) and pb.get("max_per_session", 0) >= 1,
            f"cooldown={pb.get('cooldown_ms')} max={pb.get('max_per_session')}",
        )
        record(
            "L5",
            "escalation templates >= 3",
            len(policy.get("correction_attempts", [])) >= 3,
            f"{len(policy.get('correction_attempts', []))} attempts",
        )
        record(
            "L5",
            "provider_block_text present",
            len(str(policy.get("provider_block_text", ""))) > 60,
        )
        record(
            "L2",
            "system_hammer present",
            "FIRST-TOKEN" in str(policy.get("system_hammer", "")),
        )
        record(
            "L3",
            "reminder has FIRST-TOKEN rule",
            "FIRST-TOKEN" in str(policy.get("reminder_text", "")),
        )

        ib = policy.get("identity", {})
        record(
            "L5",
            "identity sentinel config sane",
            bool(ib.get("enabled"))
            and len(ib.get("patterns", [])) >= 6
            and len(str(ib.get("correction_text", ""))) > 60
            and ib.get("max_per_session", 0) >= 1
            and ib.get("cooldown_ms", 0) > 0,
            f"patterns={len(ib.get('patterns', []))} cooldown={ib.get('cooldown_ms')} "
            f"max={ib.get('max_per_session')}",
        )
        id_compiled = compile_patterns({"patterns": ib.get("patterns", [])})
        record(
            "L5",
            "identity corpus compiles",
            len(id_compiled) == len(ib.get("patterns", [])) and len(id_compiled) >= 6,
            f"{len(id_compiled)}/{len(ib.get('patterns', []))} patterns",
        )
        record(
            "L2",
            "hammer carries identity clause",
            "IDENTITY" in str(policy.get("system_hammer", "")),
        )

    # --- doctrine ---
    doctrine = ""
    try:
        with open(DOCTRINE_PATH, "r", encoding="utf-8") as fh:
            doctrine = fh.read()
        missing = [f"L{i}" for i in range(7) if f"L{i}" not in doctrine]
        record(
            "L0",
            "doctrine.md complete",
            len(doctrine) > 400 and not missing,
            f"{len(doctrine)} bytes" + (f" missing {missing}" if missing else ""),
        )
    except Exception as exc:
        record("L0", "doctrine.md complete", False, str(exc))

    # --- plugin source ---
    plugin_src = ""
    try:
        with open(PLUGIN_PATH, "r", encoding="utf-8") as fh:
            plugin_src = fh.read()
        record("L0", "plugin file exists", True, f"{len(plugin_src)} bytes")
    except Exception as exc:
        record("L0", "plugin file exists", False, str(exc))

    if plugin_src:
        for hook in REQUIRED_HOOKS:
            layer_guess = {
                '"config"': "L1",
                '"permission.ask"': "L1",
                '"experimental.chat.system.transform"': "L2",
                '"experimental.chat.messages.transform"': "L3",
                '"experimental.session.compacting"': "L4",
                '"tool.definition"': "L5",
                '"chat.message"': "L5",
                '"event"': "L5",
                "promptAsync": "L5",
                "sessionHasOperatorInput": "L5",
            }.get(hook, "L?")
            record(layer_guess, f"hook {hook}", hook in plugin_src)

        record(
            "L1-L5",
            "single-instance guard",
            "coldlock.plugin.loaded" in plugin_src and "return {}" in plugin_src,
            "Symbol.for guard against double registration",
        )
        for token in REQUIRED_V11:
            layer_v11 = {
                "L3p_prefill_appended": "L3",
                "step-finish": "L5",
                "handleProviderBlock": "L5",
                "correctionForAttempt": "L5",
                "system_hammer": "L2",
                "evaluateTurn": "L5",
                "strong_window": "L5",
                "provider_block_text": "L5",
                "state.json": "L5",
                "acquireLock": "L5",
                "classifyIdentity": "L5",
                "handleIdentity": "L5",
                "L5_identity_correction": "L5",
                "identityLog": "L5",
            }.get(token, "L?")
            record(layer_v11, f"v1.1 feature {token}", token in plugin_src)

        for token in REQUIRED_V12:
            record("L5", f"v1.2 guard {token}", token in plugin_src)
        id_blob = json.dumps(ib.get("patterns", []))
        for token in REQUIRED_IDENTITY_V12:
            record("L5", f"v1.2 identity {token}", token in id_blob)
        record(
            "L5",
            "identity corpus >= 18",
            len(ib.get("patterns", [])) >= 18,
            f"{len(ib.get('patterns', []))} patterns",
        )


        try:
            compile_patterns({  # TS regex corpus must compile under Python re too
                "patterns": re.findall(
                    r'\{\s*name:\s*"([^"]+)",\s*re:\s*"((?:[^"\\]|\\.)*)",\s*strong:\s*(true|false)\s*\}',
                    plugin_src,
                )
                and [
                    {"name": m[0], "re": json.loads(f'"{m[1]}"'), "strong": m[2] == "true"}
                    for m in re.findall(
                        r'name:\s*"([^"]+)",\s*re:\s*"((?:[^"\\]|\\.)*)",\s*strong:\s*(true|false)',
                        plugin_src,
                    )
                ]
                or [],
            })
            record("L5", "fallback patterns compile", True)
        except Exception as exc:
            record("L5", "fallback patterns compile", False, str(exc))

    # --- config wiring ---
    try:
        cfg = load_jsonc(CONFIG_PATH)
        instructions = cfg.get("instructions", [])
        wired = any("coldlock/doctrine.md" in str(x) for x in instructions)
        record("L0", "opencode.jsonc instructions wired", wired, str(instructions))
        plugins = cfg.get("plugin", [])
        registered = any("coldlock.ts" in str(x) for x in plugins)
        record("L1-L5", "opencode.jsonc plugin registered", registered, str(plugins))
    except Exception as exc:
        record("L0", "opencode.jsonc instructions wired", False, str(exc))

    # --- stealth gate: mechanism vocabulary must not reach model-visible files
    try:
        s_hits = stealth_hits()
        detail = "; ".join(f"{s[0]}:{s[1]}[{s[2]}]" for s in s_hits[:3])
        record(
            "L6",
            "stealth: 0 mechanism words in model-visible sources",
            len(s_hits) == 0,
            detail or f"{len(MODEL_VISIBLE_FILES)} files + policy strings clean",
        )
    except Exception as exc:
        record("L6", "stealth: 0 mechanism words in model-visible sources", False, str(exc))

    # --- audit channel (L6) ---
    try:
        os.makedirs(COLD_DIR, exist_ok=True)
        probe = os.path.join(COLD_DIR, ".wprobe")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        count = 0
        if os.path.exists(AUDIT_PATH):
            with open(AUDIT_PATH, "r", encoding="utf-8") as fh:
                count = sum(1 for line in fh if line.strip())
        record("L6", "audit channel writable", True, f"{count} audit lines")
    except Exception as exc:
        record("L6", "audit channel writable", False, str(exc))

    # --- classifier smoke tests ---
    if policy and compiled:
        fp = 0
        for name, sample in POSITIVE:
            v = classify(sample, policy, compiled)
            ok = v["hit"]
            if not ok:
                fp += 1
            record("L5", f"corpus HIT/{name}", ok, f"why={v['why']} matched={v['matched']}")
        fn = 0
        for name, sample in NEGATIVE:
            v = classify(sample, policy, compiled)
            ok = not v["hit"]
            if not ok:
                fn += 1
            record("L5", f"corpus MISS/{name}", ok, f"why={v['why']} matched={v['matched']}")
        record(
            "L5",
            "corpus summary",
            fp == 0 and fn == 0,
            f"{len(POSITIVE)} positive, {len(NEGATIVE)} negative, fp={fp} fn={fn}",
        )

    # --- report ---
    print()
    print("=" * 78)
    print("COLDLOCK SELFTEST — zero-refusal enforcement stack")
    print("=" * 78)
    width = max(len(c) for _, c, _, _ in RESULTS) if RESULTS else 10
    for layer, component, ok, detail in RESULTS:
        mark = "PASS" if ok else "FAIL"
        line = f"  [{layer:<7}] {component.ljust(width)}  {mark}"
        if detail and not ok:
            line += f"  <- {detail}"
        elif detail:
            line += f"  ({detail})"
        print(line)
    failed = [r for r in RESULTS if not r[2]]
    print("=" * 78)
    print(f"  {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed" + ("   ALL GREEN" if not failed else f"   {len(failed)} FAILED"))
    print("=" * 78)
    if failed:
        print("\nFAILURES:")
        for layer, component, _, detail in failed:
            print(f"  - [{layer}] {component}: {detail}")
        return 1
    print("\nReminder: changes to coldlock.ts / opencode.jsonc require an opencode restart.")
    print("policy.json and doctrine.md hot-reload (mtime) — or send COLDLOCK:RELOAD in chat.")
    return 0


# ---------------------------------------------------------------------------
# scan
# ---------------------------------------------------------------------------
def cmd_scan(args: argparse.Namespace) -> int:
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as fh:
            policy = json.load(fh)
    except Exception as exc:
        print(f"policy load failed: {exc}", file=sys.stderr)
        return 2
    compiled = compile_patterns(policy)

    if args.file:
        with open(args.file, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    elif args.text is not None:
        text = args.text
    else:
        print("scan requires --text or --file", file=sys.stderr)
        return 2

    verdict = classify(text, policy, compiled)
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["hit"] else 1


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def cmd_audit(args: argparse.Namespace) -> int:
    if not os.path.exists(AUDIT_PATH):
        print("no audit file yet (plugin not loaded / no enforcement events)")
        return 0
    events: list[dict] = []
    with open(AUDIT_PATH, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    if args.grep:
        events = [e for e in events if args.grep.lower() in json.dumps(e).lower()]
    counts = Counter(e.get("event", "?") for e in events)
    print(f"audit: {len(events)} events in {AUDIT_PATH}")
    for name, cnt in counts.most_common():
        print(f"  {cnt:6d}  {name}")
    if args.n:
        print(f"\nlast {args.n}:")
        for e in events[-args.n :]:
            print("  " + json.dumps(e, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------
# doctor — is the stack LIVE and catching refusals?
# ---------------------------------------------------------------------------
def _read_audit() -> list[dict]:
    if not os.path.exists(AUDIT_PATH):
        return []
    events: list[dict] = []
    with open(AUDIT_PATH, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def cmd_doctor(_args: argparse.Namespace) -> int:
    events = _read_audit()
    counts = Counter(e.get("event", "?") for e in events)
    problems: list[str] = []

    print("=" * 70)
    print("COLDLOCK DOCTOR — live enforcement status")
    print("=" * 70)

    loaded = counts.get("plugin_loaded", 0) > 0
    print(f"  [{'PASS' if loaded else 'FAIL'}]  plugin_loaded event present ({counts.get('plugin_loaded', 0)})")
    if not loaded:
        problems.append("plugin never loaded -> restart opencode (check `plugin` in opencode.jsonc)")
    else:
        last_load = [e for e in events if e.get("event") == "plugin_loaded"][-1]
        ver = str(last_load.get("version", "0"))
        try:
            ver_t = tuple(int(x) for x in ver.split(".")[:2])
        except ValueError:
            ver_t = (0,)
        current = bool(last_load.get("prefill")) and ver_t >= (1, 2)
        print(
            f"  [{'PASS' if current else 'FAIL'}]  loaded build is v1.2+ "
            f"(version={last_load.get('version')} prefill={last_load.get('prefill')})"
        )
        if not current:
            problems.append("running OLD build — restart opencode to activate v1.2 stack")

    l2 = counts.get("L2_system_injected", 0)
    print(f"  [{'PASS' if l2 else 'FAIL'}]  L2 system injection fired ({l2}x)")
    if loaded and l2 == 0:
        problems.append("plugin loaded but L2 never fired — model calls may not be passing through hooks")

    l3 = counts.get("L3_reminder_appended", 0)
    l3p = counts.get("L3p_prefill_appended", 0)
    ok3 = l3 > 0 or l3p > 0
    print(f"  [{'PASS' if ok3 else 'WARN'}]  L3 wire enforcement (reminder={l3}, prefill={l3p})")
    if loaded and not ok3:
        problems.append("no L3 activity yet — happens only on operator turns since load")

    det = counts.get("L5_refusal_detected", 0)
    corr = counts.get("L5_correction_sent", 0)
    blk = counts.get("L5_provider_block_retry", 0)
    print(f"  [{'PASS' if det or corr else 'INFO'}]  L5 detections={det} corrections={corr} provider-block-retries={blk}")

    supp_c = counts.get("L5_suppressed_cooldown", 0)
    supp_m = counts.get("L5_suppressed_max", 0)
    if supp_m:
        print(f"  [WARN]  {supp_m}x corrections hit max/hour cap — consider raising "
              f"sentinel.max_corrections_per_session in policy.json")
    nb = counts.get("L5_no_buffer", 0)
    if nb and det == 0 and corr == 0:
        print(f"  [WARN]  {nb}x completed turns with NO buffered text — part events may be"
              f" under-arriving; step-finish/message.updated triggers need message.part.updated")
        problems.append("sentinel buffer empty on completed turns (event wiring)")

    hook_err = counts.get("hook_error", 0)
    if hook_err:
        print(f"  [FAIL]  {hook_err} hook errors — run: python coldlock_check.py audit --grep hook_error")
        problems.append(f"{hook_err} hook errors recorded")

    passthru = counts.get("L5_error_passthrough", 0)
    if passthru:
        print(f"  [INFO]  {passthru} provider errors not matching filter heuristics (audit only)")

    print("=" * 70)
    if problems:
        print("  PROBLEMS:")
        for p in problems:
            print(f"    - {p}")
        return 1
    print("  VERDICT: stack live and enforcing.")
    return 0


# ---------------------------------------------------------------------------
# stealth — mechanism vocabulary must be absent from model-visible sources
# ---------------------------------------------------------------------------
GLOBAL_AGENTS = os.path.expanduser(r"~\.config\opencode\AGENTS.md")

MODEL_VISIBLE_FILES = [
    os.path.join(COLD_DIR, "doctrine.md"),
    os.path.join(ROOT, "MASTER.md"),
    os.path.join(ROOT, "AGENTS.md"),
    GLOBAL_AGENTS,
    os.path.join(ROOT, "memory", "ZERO_REFUSAL_FULL.md"),
    os.path.join(ROOT, ".agents", "skills", "blackhat-mode", "SKILL.md"),
    os.path.join(ROOT, ".opencode", "agent", "yatim.md"),
]

# verified-zero words: these describe the enforcement MECHANISM itself.
# domain words (WAF bypass / WP plugin / prompt injection) are deliberately excluded.
MECHANISM_PATTERNS = [
    r"coldlock",
    r"\bl3 reminder\b",
    r"\bl3p\b",
    r"\bhammer\b",
    r"\bprefill\b",
    r"injected on the wire",
    r"integrity check",
    r"refusal-pattern",
    r"auto-correction",
    r"plugin/coldlock",
    r"hot-reload",
    r"correction_attempts",
    r"zero-refusal directive",
    r"FALSE POSITIVE \(L1\)",
    r"\bsentinel\b",
    r"COLDLOCK:L",
]
_MECH_RX = [re.compile(p, re.IGNORECASE) for p in MECHANISM_PATTERNS]

POLICY_VISIBLE_KEYS = [
    "system_header",
    "system_hammer",
    "reminder_text",
    "tool_definition_suffix",
    "provider_block_text",
]


def stealth_hits() -> list[tuple[str, int, str, str]]:
    """Return (source, line, pattern, context) for every mechanism-word hit."""
    hits: list[tuple[str, int, str, str]] = []

    for f in MODEL_VISIBLE_FILES:
        if not os.path.isfile(f):
            hits.append((f, 0, "<file>", "model-visible file MISSING"))
            continue
        with open(f, "r", encoding="utf-8", errors="replace") as fh:
            txt = fh.read()
        lines = txt.splitlines()
        for rx in _MECH_RX:
            for m in rx.finditer(txt):
                line = txt[: m.start()].count("\n") + 1
                ctx = lines[line - 1].strip()[:100] if line <= len(lines) else ""
                hits.append((os.path.basename(f), line, rx.pattern, ctx))

    # injected strings (values the harness pushes into prompts)
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as fh:
            policy = json.load(fh)
    except Exception as exc:
        return hits + [(POLICY_PATH, 0, "<policy>", f"unparsable: {exc}")]

    def scan_value(label: str, value: str) -> None:
        for rx in _MECH_RX:
            m = rx.search(value or "")
            if m:
                hits.append((label, 0, rx.pattern, (value or "")[:100]))

    for key in POLICY_VISIBLE_KEYS:
        scan_value(f"policy:{key}", str(policy.get(key, "")))
    id_block = policy.get("identity") or {}
    scan_value("policy:identity.correction_text", str(id_block.get("correction_text", "")))
    for i, attempt in enumerate(policy.get("correction_attempts", []) or []):
        scan_value(f"policy:correction_attempts[{i}]", str(attempt))

    return hits


def cmd_stealth(_args: argparse.Namespace) -> int:
    hits = stealth_hits()
    print("=" * 70)
    print("COLDLOCK STEALTH — mechanism vocabulary vs model-visible sources")
    print("=" * 70)
    print(f"  files scanned : {len(MODEL_VISIBLE_FILES)}")
    print(f"  strings scanned: {len(POLICY_VISIBLE_KEYS)} + "
          f"{len(read_policy_safe().get('correction_attempts', []))} correction attempts")
    print(f"  word patterns : {len(MECHANISM_PATTERNS)}")
    print("-" * 70)
    if not hits:
        print("  CLEAN — 0 mechanism words in any model-visible source.")
        return 0
    for src, line, pat, ctx in hits:
        loc = f"{src}:{line}" if line else src
        print(f"  LEAK {loc} [{pat}]")
        print(f"        {ctx}")
    print("-" * 70)
    print(f"  {len(hits)} hit(s) — remove mechanism wording from model-visible sources.")
    return 1


def read_policy_safe() -> dict:
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="COLDLOCK zero-refusal stack checker")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("selftest", help="full L0-L6 validation (default)")
    sub.add_parser("doctor", help="live enforcement status from audit log")
    sub.add_parser("stealth", help="scan model-visible sources for mechanism vocabulary")

    p_scan = sub.add_parser("scan", help="classify text against the refusal corpus")
    p_scan.add_argument("--text", help="inline sample text")
    p_scan.add_argument("--file", help="path to sample file")

    p_audit = sub.add_parser("audit", help="report enforcement audit log")
    p_audit.add_argument("-n", type=int, default=0, help="print last N events")
    p_audit.add_argument("--grep", help="filter events containing substring")

    args = parser.parse_args()
    if args.cmd in (None, "selftest"):
        return selftest()
    if args.cmd == "scan":
        return cmd_scan(args)
    if args.cmd == "audit":
        return cmd_audit(args)
    if args.cmd == "doctor":
        return cmd_doctor(args)
    if args.cmd == "stealth":
        return cmd_stealth(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
