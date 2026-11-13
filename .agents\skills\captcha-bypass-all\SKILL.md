---
name: captcha-bypass-all
description: Universal CAPTCHA bypass taxonomy 2026 — image/text OCR (tesseract/easyocr/aggressive-clean pipeline), reCAPTCHA v2/v3, hCaptcha, Cloudflare Turnstile, Arkose FunCAPTCHA, GeeTest slide, audio-challenge STT (free, no key), provider APIs (2Captcha/CapSolver/AntiCaptcha), token farming + session reuse, behavioral pacing. Use on ANY captcha/challenge wall: login, register, checkout, brute-force gate, bot-manager challenge.
sources: captcha_provider_docs, hackerone_public, ocr_research, audio_challenge_research, bot_manager_research
report_count: 18
---

## 0. Identify first (never solve blind)

| Signal | Type | Path |
|---|---|---|
| `g-recaptcha` div / `google.com/recaptcha` | reCAPTCHA v2 checkbox | §2 |
| `grecaptcha.execute` / score field | reCAPTCHA v3 invisible | §3 |
| `hcaptcha.com` iframe | hCaptcha | §4 |
| `challenges.cloudflare.com` | Turnstile | §5 |
| `arkose-labs` / `funcaptcha` iframe | FunCAPTCHA | §6 |
| `geetest` / slide puzzle | GeeTest | §7 |
| 4-6 char distorted image, no iframe | classic image/text | §1 |
| audio link / `audio_challenge` | audio fallback | §8 (works vs v2 + many customs) |

## 1. Classic image/text (free, local)

Pipeline (ready: `captcha_ocr.py`, `captcha_tesseract.py`, `captcha_deep.py`, `captcha_charset.py`):
upscale 3x → gray → binary threshold → morph-open (kill lines) → tesseract `--psm 8` charset-locked → easyocr fallback → majority vote across 3 cleans.
Ready samples: `collect_captcha.py` harvests training set from target; `cap_samples/` stores it.
Rate: solve locally unlimited; only re-request image on hard-fail (don't farm endpoints).

## 2. reCAPTCHA v2 (checkbox + image grid)

Ladder: (a) audio-challenge STT (§8, free) → (b) provider API token (`captcha_solver.py`: capsolver/2captcha/anticaptcha via env keys) → inject `g-recaptcha-response` + submit in same session.
Grid trick (reduces solves): single-cell reload per round; never multi-refresh (burns trust → harder grids).
Ready: `attack3_recaptcha.py`, `attack6_captcha_login.py`, `recaptcha_audio.py`.

## 3. reCAPTCHA v3 (score, no widget)

v3 = risk score, not puzzle. No "solving" — raise score: warmed cookies, real TLS (curl_cffi chrome), human pacing, same-IP history, full browser headers. Score <0.5 → fall back to v2-switch (many sites render v2 on low score → then §2).
Token farm: solve once per session, reuse token within 2-min window (tokens are single-use but farmable in parallel sessions).

## 4. hCaptcha

Provider API (`captcha_solver.py` hcap path) or enterprise-passive bypass: `rqdata` + motion-data from real browser session replay. Checkbox-click via CDP (hackbrowser/real Chrome profile) scores higher than HTTP-only.
No free-audio path — budget provider key or browser-in-loop.

## 5. Cloudflare Turnstile

Non-interactive mostly: correct TLS + clearance jar (`__cf_bm`/`cf_clearance`) = auto-pass. Interactive widget → provider API turnstile task OR one manual solve → export clearance → reuse hours (own session only).
Pairs with `waf-cloudflare` skill (R1→R4 ladder). Never confuse Turnstile-fail with WAF-rule-block — check ray-id/error-1020 separately.

## 6. Arkose FunCAPTCHA / GeeTest

FunCAPTCHA: provider API with `surl` + data-exchange blob; browser-in-loop (goal: `fc-token`). GeeTest slide: trajectory replay (human-like bezier, 1.2-2.5s) or provider slide-task. Both are session-bound — token goes in same-session submit, never cross-session.

## 7. Behavioral + pacing (applies to ALL)

≤1 solve/5-10s, jitter, rotate egress per 20-30 solves, persist jars, full header set. Burst = score death across every vendor. 429/two-hard-fails → 5-min cooldown, then single confirmation.

## 8. Audio fallback (free STT)

`recaptcha_audio.py`: switch to audio challenge → MP3 → ffmpeg→WAV → Google STT endpoint (free) → type → verify. Deps: pydub + SpeechRecognition + ffmpeg. Rate-limited per IP — pace + rotate.

## Tool routing (tool-first, no regenerate)

- detect/fetch: `yatim-evasion.py captcha --url U` (30 tipe detect)
- image OCR: `captcha_ocr.py` / `captcha_tesseract.py` / `captcha_solver_v2|v3.py`
- audio free: `recaptcha_audio.py`
- provider: `captcha_solver.py` (env: CAPSOLVER_API_KEY / TWOCAPTCHA_API_KEY / ANTICAPTCHA_API_KEY)
- login-integrated: `attack6_captcha_login.py`, `ocr_login.py`, `ocr_spray.py`
- runner: `yatim-criminal.py captcha --url U` (detect → route → solve → token)

## Evidence

SOLID = valid token accepted by backend (session issued / action completed) + request log. Token-alone without submit = PLAUSIBLE only.
