---
name: waf-aws
description: AWS WAF (managed SQLi/XSS rules + rate-based + Bot Control) bypass — rule-group identification via 403 JSON shape, size-constraint gaps, label-based allowlist behavior, token-domain session handling. Use on x-amzn-waf / awselb / CloudFront + 403 JSON {"message":"Forbidden"}, AWSManagedRulesSQLi/XSS names in headers.
sources: aws_waf_docs, hackerone_public, cloud_security_research
report_count: 10
---

## Fingerprint

- `403 {"message":"Forbidden"}` with `x-amzn-RequestId` / `x-amz-apigw-id`; CloudFront `x-cache: Error from cloudfront`.
- Rate-based rule = 429-ish 403 after burst, clears after 5 min (vs sticky managed-rule block).
- API Gateway flavor: JSON error shape, no HTML.

## Gaps that work

1. **Size-constraint first:** AWS often caps inspected body at 8KB — but small-target rule is the opposite: payloads > limit SKIP inspection on some configs. Test both: tiny differential first, then 8KB+ padded variant.
2. **JSON parse confusion:** `{"a":1/**/,"id":"1' OR '1'='1"}` — managed SQLi rules regex the raw body; backend parser strips comments first. PG `::jsonb->>'a'` smuggle breaks tokenizer similarly.
3. **Header/cell split:** move injectable from body param (inspected) to header the backend logs into query (`X-Forwarded-For`), or to second param the rule group doesn't cover (test each param alone with `'`).
4. **Rate-rule separation:** burst 3, pause 60s, resume — rate rule and sqli rule have different windows; don't let 429 convince you the sqli is patched.
5. **Method override:** `X-HTTP-Method-Override: PUT` + POST body — some rule sets key on method+path combo.

## Evidence

SOLID = managed-rule 403 sample vs same-logic passed sample (differential), noting which rule family fired (SQLi vs rate vs bot). Never claim bypass on rate-rule expiry alone — re-fire immediately to confirm persistence.
