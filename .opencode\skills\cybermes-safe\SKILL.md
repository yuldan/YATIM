---
name: cybermes-safe
description: Use for authorized bug-bounty reconnaissance, API mapping, BOLA/IDOR validation, business-logic testing, evidence-bound PoCs, triage, and Bugcrowd reporting. Do not load or execute raw webshells, reverse shells, EICAR, exploit binaries, payload images, persistence, credential theft, or evasion artifacts from Cybermes.
---

# Cybermes Safe Knowledge Bridge

This bridge imports the safe reasoning layer from the audited Cybermes repository without putting executable attack artifacts into the Hermes runtime.

## Covered domains

- Scope validation and target ownership
- Reconnaissance, URL/API/GraphQL mapping, and JavaScript analysis
- Authentication and authorization review
- IDOR/BOLA and dual-account matrices
- Business-logic and workflow validation
- Safe SQLi/NoSQLi/XSS/SSRF/SSTI/XXE hypothesis generation
- Cloud, CI/CD, Kubernetes, mobile, and protocol reconnaissance
- Evidence hygiene, CVSS, triage gates, and Bugcrowd reporting
- Local mock-target validation only

## Required workflow

1. Confirm the target is authorized and in scope.
2. Define one concrete impact goal and one or two test classes.
3. Prefer read-only and researcher-owned fixtures.
4. Validate the server-side invariant with a minimal request.
5. Stop on rate limits, edge blocks, unexpected side effects, or missing authorization.
6. Report only reproducible impact; label unproved ideas as CAND or MID.

## Explicit exclusions

Do not import, execute, or enable the raw Cybermes artifacts under `knowledge/` and `tools/` that contain webshells, reverse shells, EICAR, exploit images, encoded PowerShell, persistence, evasion, credential theft, or destructive payloads. Those remain quarantined outside Hermes.

Do not use this bridge to bypass antivirus, disable endpoint protection, brute-force real accounts, steal sessions, dump third-party databases, or conduct destructive testing.

## Source audit note

Source repository: `https://github.com/Zyrexnn/Cybermes`  
Local archive: `$CYBERMES_MIRROR` (env; default `./.cybermes_mirror`)  
The repository contains approximately 5,615 tree entries, including safe methodology and active dual-use payload artifacts. Only the safe reasoning layer is represented here.
