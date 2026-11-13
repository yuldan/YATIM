# Bot-gate classification + target surface maps (2026-08-12 wave)

## Bot-gate classifier — check these BEFORE burning solver/proxy retries

| Gate | How to detect | What works | What doesn't |
|------|---------------|------------|--------------|
| Cloudflare managed challenge | response has `cf-ray` header, body has "Just a moment…" / turnstile / managed_check | Boterdrop `/clearance` (same-IP replay + ALL cookies + returned UA — see SKILL.md 15c2) | curl UA replay, cookie-only replay from other IP |
| Backend self-built 403 | 403 body, NO `cf-ray`, NO challenge markers (Indeed: `<html lang=en>` lightningcss styled page) | headed browser, real fingerprint, or account | cf_clearance, any cookie trick |
| Akamai KPSDK | 429 body starts `window.KPSDK={...}` (Afterpay `portalapi.afterpay.com`) | browser sensor data (akamai-bm cookie), or account session | Boterdrop `/clearance`, direct curl from any IP |
| reCAPTCHA v2 widget | bundle has `grecaptcha.render(el,{callback:…,sitekey:…})` (checkbox) | human click or dedicated v2 solver | Boterdrop `/recaptchaV3` — HANGS forever on v2 key |
| reCAPTCHA Enterprise | bundle uses `recaptcha/enterprise.js` + `grecaptcha.enterprise.execute` | dedicated enterprise solver (2captcha-class) | Boterdrop v3 tokens (server rejects `bcpay.auth.recaptcha`) |
| API-key gateway | route 404 → 403 with "Invalid API key" naming format | extract hardcoded key from client bundle (X-Public-API-Key, api_code, siteKey) or dev portal | path guessing |
| OAuth GraphQL | `Authorization: Bearer <garbage>` flips "API Key required" → "Invalid OAuth token" | real OAuth token from session | header variants, Origin bypass (bypasses CSRF 400 only) |

## Afterpay (Bugcrowd `afterpay`, BNPL eCommerce) — surface map 2026-08-12

Hosts (from `portal.afterpay.com/au/` HTML preconnects + bundle):
- `portal.afterpay.com/au/` — portal SPA
- `portalapi.afterpay.com` — main API (all `/portal/consumers/*`)
- `card-api.au.payments.afterpay.com` — card API
- Stripe cardverify_public bundled

86 consumer endpoints under `/portal/consumers/*` (from `main.64606eef….js` — extract with regex `["'](/portal/consumers/[a-z0-9/_.-]*)["']`):
- Auth: `/auth/otp/send`, `/auth/otp/login` (OTP login — no password!), `/auth/login`, `/auth/2fa/code`, `/auth/2fa/check-code`, `/auth/reset*`, `/auth/changepassword`
- Account: `/account`, `/account/account-details`, `/account/bank-accounts/*` (link-account, add-public-token, create-link-token), `/account/creditcards/*` (initiate-new, confirm-new, canceled/*), `/account/change-email/*`, `/account/change-mobile/*`, `/account/mobile`, `/account/deactivate`, `/account/reactivate`
- Financial: `/amount-due-summary`, `/paymentschedule/due`, `/paymentschedule/overdue`, `/paymentschedule/paynow/*`, `/hardship/paynow/*`, `/billing-agreements`, `/limit`, `/payment-routing`
- Identity: `/identities/verify`, `/identities/drivers-licence`, `/identities/medicare`, `/identities/passport*`
- Reg: `/registrations*`, `/emails/lookup` (user-enum candidate), `/sessions`, `/shipping-addresses`, `/tags`, `/oauth/authorize`, `/oauth/confirm-access*`, `/promotion/codes/assign`

Probe results: all auth-gated (401 `{"errorCode":"unauthorized"}`) or 429 KPSDK from BOTH local and VPS IP. `emails/lookup` = user enum candidate but blocked by Akamai until a real browser session exists. OTP email login = no-KYC signup path (@bugcrowdninja email works) — best next step.

## MyFitnessPal (Bugcrowd `myfitnesspal-mbb`, Healthcare) — surface 2026-08-12

- API base: `api.myfitnesspal.com` (from `__ENV.MFP_PUBLIC_API_HOST`)
- Env config injected as `window['__ENV'] = {...}` in page HTML — extract with regex `window\[['"]__ENV['"]\] = (\{.*?\})</script>` then `json.loads`. Keys include RECAPTCHA_SITE_KEY_V3, STRIPE_PUBLISHABLE_KEY, COMMUNITY_CLIENT_ID, MFP_PUBLIC_API_HOST.
- `window.__ENV?.[e]` getter pattern in bundles; `MFP_API_CLIENT_ID` is server-only (NOT in __ENV) — API v2 needs header `mfp-client-id` (any value passes format check) + `Authorization`.
- API v2 routes: `/v2/foods/search` (400 "Missing HTTP header: Authorization"), `/v2/exercises`, `/v2/diary/weekly/<date>` (IDOR candidate — diary date in URL), `/v2/reports/nutrition`, `/v2/meals/search`. Use `/v2/` prefix (NOT `/api/v2` — that's the Next.js SPA 404).
- NextAuth live: `/api/auth/providers` shows `bolt-admin` Credentials provider; `/api/auth/csrf` returns csrfToken; login callback `/api/auth/callback/bolt-admin` returns uniform `CredentialsSignin` for valid+invalid emails (no user enum).
- `/register` 302 → `/profile/register` which hits a CF challenge (`/cdn-cgi/challenge-platform`) — 403 without clearance. Register flow = Boterdrop `/clearance` candidate (CF, not Akamai).

## Okta free-trial (Bugcrowd `okta`) — flow 2026-08-12

- Form: `okta.com/free-trial/workforce-identity/` (also `/free-trial/` route), Next.js app.
- Config in chunk `127-07b8236d7d72cca8.js`: `RECAPTCHA_KEY="6LeaS6UZAAAAADd6cKDSXw4m2grRsCpHGXjAFJcL"`, `FREE_TRIAL_FORM_ID="okta_it_freetrial_form"`, `MARKETO_BASE_URL=pages.okta.com`.
- **reCAPTCHA is v2 WIDGET** — chunk `37-09eed4b732f13553.js` does `grecaptcha.render(s.current, {callback:"recaptchaCallback", sitekey: RECAPTCHA_KEY, hl:…})` and sets field `gRecaptchaResponse`. Boterdrop `/recaptchaV3` hangs forever on this key — do not retry.
- Submit: `POST /free-trial/api/free-trial/` JSON `{...formFields, gRecaptchaResponse, utms:{current,session,original}}`; empty captcha → 500 generic. Meeting-request variant posts to `/free-trial/api/meeting-request/`.
- Public oracle APIs (boolean-only, by design — not findings): `GET /free-trial/api/email-validation/?email_domain=X` → `{"isBusinessEmail":bool}`, `GET /free-trial/api/meeting-request/?email_domain=X` → `{"meetingRequestAllowed":bool}`.
