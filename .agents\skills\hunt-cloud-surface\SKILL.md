---
name: hunt-cloud-surface
description: Cloud-asset surface hunting — S3/GCS/Azure bucket enumeration (name permutations, ListBucketResult open-bucket proof), cloud URL harvest from JS/endpoints, CloudFront origin check, bucket write-test discipline. Use on any target with cloud footprint, SaaS with uploads/assets, or when recon stage cloud flags candidates.
sources: hackerone_cloud_reports_2025_2026, cloud_enum_research, OWASP_cloud_misconfig
report_count: 12
---

## Enumerate (read-only first)

Bucket stems from domain + variants: `{stem}`, `-backup`, `-assets`, `-static`, `-media`, `-uploads`, `-prod`, `-dev`, `-staging`, `-public`, `-files`. Forms: `{c}.s3.amazonaws.com`, `s3.amazonaws.com/{c}`, `{c}.s3.{region}.amazonaws.com`, `storage.googleapis.com/{c}`, `{c}.storage.googleapis.com`, `{c}.blob.core.windows.net`.
Ready: `python recon.py --target D --stages cloud,report --fast` (bounded 35 req, fast 12).

## Verdict ladder (per bucket)

| Response | Meaning | Next |
|---|---|---|
| 200 + `ListBucketResult` | OPEN listing = finding | enumerate keys, check sensitive files |
| 200 XML `AccessDenied` | exists, closed listing | try key-guess (`/.env`, `/backup.zip`) — 3 max |
| 403 | exists, closed | note, move on |
| NoSuchBucket/NXDOMAIN | not exist | drop |

## Write-test (ONLY with explicit scope + care)

Unauth PUT of canary `poc-<ts>.txt` → GET verify → DELETE immediately. Any real data touched = STOP + report. Never list-rinse 10k keys into evidence (sample 20, count total).

## Harvest side

Grep JS/wayback/endpoints for `s3.amazonaws.com`, `storage.googleapis.com`, `blob.core.windows.net`, `cloudfront.net` → direct object URLs often lack auth. CloudFront `*.cloudfront.net` → origin behavior check (direct S3 origin?).

## Evidence

SOLID = open listing or readable object via unauth GET + replay pair (request/response, redacted content sample). Closed/403-only = OBSERVED, not a finding.
