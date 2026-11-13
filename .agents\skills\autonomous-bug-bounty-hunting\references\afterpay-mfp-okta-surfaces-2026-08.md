# Afterpay / MyFitnessPal / Okta surface maps — 2026-08-12 (Bugcrowd sweep)

Session verdict: 0 findings. All three targets mapped via bundle-only recon then
blocked by distinct gates. Surface maps remain valuable for next session.

---

## Afterpay (Bugcrowd `afterpay`, eCommerce BNPL, Block program) — DEEP1, 0 finding

### Surface
- Web portal: `portal.afterpay.com/en-AU` (Next.js SPA, app version `3.211.0`)
- API host: `portalapi.afterpay.com` (Cloudflare edge + Akamai KPSDK)
- Card API: `card-api.au.payments.afterpay.com`
- Docs/landing: `www.afterpay.com`

### 86 consumer endpoints (`/portal/consumers/*`) — extracted from main bundle
`account`, `account/account-details`, `account/bank-accounts/*` (create-link-token,
link-account, add-public-token), `account/creditcards/*` (initiate-new, confirm-new,
canceled/*), `account/change-email/*`, `account/change-mobile/*`, `account/credit-check/consent`,
`account/deactivate|reactivate`, `account/mobile`, `account/sms-verification`,
`amount-due-summary`, `apple-pay-sessions`, `auth/2fa/check-code`, `auth/2fa/code`,
`auth/changepassword`, `auth/login`, `auth/logout`, `auth/otp/login`, `auth/otp/send`,
`auth/reset/*` (check-code, check-email-option-eligibility, check-two-factor-challenges,
code, reset-with-two-factor-challenges), `billing-agreements`, `card-scan/check`,
`card-scan/civ`, `cards`, `emails/lookup`, `enabled-cards`, `hardship/paynow/*`,
`identities/verify`, `identities/drivers-licence|medicare|passport*`, `limit`,
`oauth/authorize|confirm-access|confirm-access-checkout|permissions|tags/*`,
`payment-routing`, `paymentschedule/due|overdue|paynow/*`, `persistent-login/*`,
`promotion/codes/assign`, `registrations` + `registrations/confirm|email|email-verification|
mobile|sms-verification`, `report/2020`, `sessions`, `shipping-addresses`,
`subscriptions/marketing*`, `tags`.

### Gate classification (KEY LESSON)
- KPSDK sensor requests (`/149e9513-…/fp`, `ips.js`, `tl`) return **200** from a real
  browser — sensor works fine.
- BUT `emails/lookup`, `registrations`, `auth/otp/send` return **429 for EVERY client**:
  browser real (VPS), browser real (local residential IP via Camoufox), curl local,
  curl VPS, `page.fetch` manual, and the app-native submit path.
- Verdict: **anti-enum by design.** The 429 IS the protection — not a solver failure,
  not an IP flag, not missing headers. Do NOT burn retries or patch solvers.
- Post-auth endpoints (`account`, `tags`, `enabled-cards`, `amount-due-summary`) return
  clean **401** with `{"errorCode":"unauthorized"}` — normal auth wall, only testable
  with a real session.

### Registration is APP-ONLY (no web signup)
- `/en-AU/signup` → single email input → submit → `POST /portal/consumers/emails/lookup`
  → 429 → UI text: "Need to create an account? Download the Afterpay app".
- User pref: web/API only, no app install → **STOP, write MID, pivot.**

### Exact request shape (for future replay after an account exists)
```
POST https://portalapi.afterpay.com/portal/consumers/emails/lookup
Headers:
  x-requested-with: client:portal-redesign-v1
  x-device-fingerprint: {"fingerprint":"<32hex>","language":"en-US","timezoneOffset":-420,"resolution":"1920x1080"}
  x-profiling-session-id: <uuid>
  content-type: application/json
Body: {"email":"...","isFromRegistration":false}
```

### Cookie set observed
`__cf_bm`, `_cfuvid`, `data`, `consumer-portal-login-migration-variant`,
`pl_status`, `ap-portal-token` (JWT-ish, 255 chars — accepted as Bearer on post-auth,
still 401 = invalid session), `apt-user-country`, `KP_UIDz`, `KP_UIDz-ssn`.

---

## MyFitnessPal (Bugcrowd `myfitnesspal-mbb`, Healthcare) — surface map, 0 finding

### Auth (NextAuth)
- `https://www.myfitnesspal.com/api/auth/providers` → `bolt-admin` Credentials provider
  (plus signinUrl). `/api/auth/csrf` returns csrfToken; `/api/auth/session` → `{}`.
- Login `POST /api/auth/callback/bolt-admin` with `{email,password,csrfToken,callbackUrl,json}`:
  same `302 → /api/auth/error?error=CredentialsSignin` for valid-format vs invalid
  addresses = **no user enum**.
- Register page `/profile/register` is behind a **CF challenge** (JS orchestrate
  `chl_page`) — Boterdrop `/clearance` attempt: `clearance_fail` after 90s (page stuck
  on "Just a moment…") → not a pure-CF-managed challenge; needs interactive solve.

### Config exposure
- `window['__ENV']` JSON in homepage HTML: `RECAPTCHA_SITE_KEY_V3: 6Ldo3qAh…`,
  `STRIPE_PUBLISHABLE_KEY: pk_live_feE27wU6f0bvDJBvFoK2iyOB`,
  `COMMUNITY_CLIENT_ID: 1122755462`, `FACEBOOK_CLIENT_ID: 186796388009496`,
  `MFP_PUBLIC_API_HOST: https://api.myfitnesspal.com`, Datadog/Amplitude keys.
  **`MFP_API_CLIENT_ID` is server-only** (not in __ENV) — env getter is
  `function i(e){return window.__ENV?.[e]}`.
- All of the above are public client config by design — informational only.

### API v2 (`api.myfitnesspal.com`)
- Live routes (400 `Missing HTTP header: Authorization` = route exists, auth-gated):
  `/v2/foods/search?query=`, `/v2/exercises?query=`, `/v2/meals/search?query=`,
  `/v2/diary/weekly/<date>`, `/v2/reports/nutrition`, `/v2/foods`, `/v2/search/foods`.
- Headers: `mfp-client-id` (ANY value accepted — not validated) + `Authorization`
  (real gate). `Authorization: Bearer <junk>` → 400 "Missing HTTP header: mfp-client-id"
  if absent, then "Invalid authorization token" if present.
- `/v2/auth2/register` and similar = 404 (wrong path family).

---

## Okta free-trial (Bugcrowd `okta` territory, reward $75k) — surface map, 0 finding

### Config extraction (chunk `127-07b8236d7d72cca8.js`)
```
RECAPTCHA_ENABLED: true
RECAPTCHA_KEY: 6LeaS6UZAAAAADd6cKDSXw4m2grRsCpHGXjAFJcL   ← g-recaptcha v2 CHECKBOX
MUNCHKIN_ID: 855-QAH-699
FREE_TRIAL_FORM_ID: okta_it_freetrial_form
FREE_TRIAL_FORM_CAMPAIGN_ID: 7012A0000016X6l
MARKETO_BASE_URL: https://pages.okta.com
```

### Signup flow (chunk `37-09eed4b732f13553.js`)
- Form fields: firstName, lastName, email, phone, country + `gRecaptchaResponse`
  (hidden, set by `grecaptcha.render(el,{callback:'recaptchaCallback',sitekey:…})` =
  **v2 checkbox** — `/recaptchaV3` solver HANGS >300s on v2 keys, confirmed).
- Submit: `POST /free-trial/api/free-trial/` JSON `{...form, gRecaptchaResponse}` —
  returns 500 generic without valid token.
- Consent checkbox appears only after `gRecaptchaResponse` set (conditional render).

### Public API oracles (by design, boolean only — not findings)
- `GET /free-trial/api/email-validation/?email_domain=gmail.com` →
  `{"isBusinessEmail":false}` (blocklist bypass quirk: `gmail` w/o TLD → true — no impact).
- `GET /free-trial/api/meeting-request/?email_domain=…` →
  `{"meetingRequestAllowed":false}`.
- `/free-trial/api/free-trial/` accepts POST only (405 on GET), other `/api/*` 404.

---

## Cross-target lessons
1. **Before investing in a post-auth surface, verify the WEB signup path exists.**
   If UI says "Download the app" → app-only → STOP (user pref no-app).
2. **429 + healthy sensor = anti-enum by design** — don't treat as solver/IP failure.
3. Bundle-only recon (download chunks, regex routes/keys/config) keeps paying off —
   all three surface maps above came from zero-browser HTTP extraction.
