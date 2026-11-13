---
name: hunt-deserialization-2026
description: Deserialization hunting 2026 — Java allowlist static-initializer trigger (CVE-2026-47065: Class.forName(initialize=true) on allow-listed class BEFORE instance check), ObjectInputStream.resolveProxyClass bypass, PHP POP chains, Python pickle/YAML, Node serialization, sshd-git scoping lesson. Use on Java/PHP/Python endpoints accepting serialized blobs, session tokens, cache imports, git/ssh integrations.
sources: cve_2026_47065_zdres233, cve_java_deser_2026, hacktricks_deserialization, portswigger_deser
report_count: 10
---

## The 2026 lesson (CVE-2026-47065)

Allow-list is NOT a fix by itself: `readClassDescriptor` → `Class.forName(name, initialize=true)` runs the class's STATIC INITIALIZER before any instance check — attacker naming an allow-listed class with side-effecting static init gets code exec. Plus `resolveProxyClass` calling `Class.forName` per interface BYPASSING accepted-classes list. Test: does naming a heavy class (with static init) change timing/behavior vs nonexistent class? = oracle.

## Battery

1. **Java:** magic `AC ED 00 05` / `rO0` base64 in params/cookies/body → error diff? Proxy-class path (`$Proxy` interfaces) vs allow-list path. Time oracle on known heavy class.
2. **PHP:** `O:+8:"Class":` / `phar://` in file params; POP chain via installed libs (monolog/guzzle chains); `__wakeup/__destruct` sinks.
3. **Python:** pickle `cposix\nsystem` in session/cache/token blobs; `yaml.load` (not safe_load) → `!!python/object/apply:os.system`.
4. **Node:** `node-serialize` `{"rce":"_$$ND_FUNC$$_..."}`; `__proto__`-adjacent func revive.
5. **.NET:** ViewState `machineKey` leak → signed forge; `BinaryFormatter` in legacy endpoints.
6. **Scope lesson (sshd-git):** lib present ≠ vulnerable — verify the vulnerable CODE PATH is reachable (sshd-git only). Same discipline: gadget present ≠ exploitable; prove trigger.

## Evidence

SOLID = command/output proof (sleep/DNS callback) tied to serialized input, or gadget-chain execution log. Oracle-only (timing/error) = PLAUSIBLE + next step, never final claim.
