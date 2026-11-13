#!/usr/bin/env python3
"""
stripe3ds.py - EMV 3-D Secure 2.x / 3DS1 PaymentIntent authentication resolution engine.
=======================================================================================
Standalone CLI port of the Stripe3DS bypasser: handles native 3DS2 (`use_stripe_sdk` +
threeDSCompInd / /v1/3ds2/authenticate) and 3DS1 redirect (`redirect_to_url` + ACS form
forwarding) next_action flows, then verifies the PaymentIntent status.

Dependency strategy
-------------------
- PRIMARY : curl_cffi (TLS/browser impersonation, chrome131 default)
- FALLBACK: stdlib `requests` (no impersonation, works offline of curl_cffi)
Both expose an identical `async with session.get/post(...) as resp` surface with
`resp.json()` / `resp.text` / `resp.url`, which is all the resolver consumes.

Usage
-----
  python stripe3ds.py auto    --pi-id pi_xxx --client-secret pi_xxx_secret_yyy --key pk_test_xxx
  python stripe3ds.py resolve --file result.json [--proxy http://user:pass@host:port]
  python stripe3ds.py status  --pi-id pi_xxx --client-secret pi_xxx_secret_yyy --key pk_test_xxx
  python stripe3ds.py method  --method-url https://acs.example/method --server-trans-id UUID

Install (optional, better TLS fingerprint):
  pip install curl_cffi

All modes print a JSON result to stdout. Use --out FILE to also write it to disk.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import sys
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode, urlparse, parse_qs

__version__ = "1.0.0"

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

VERBOSE = False
USE_CURL_CFFI = True


def log(msg: str) -> None:
    """Verbose progress line -> stderr (never pollutes JSON stdout)."""
    if VERBOSE:
        sys.stderr.write(f"[stripe3ds] {msg}\n")
        sys.stderr.flush()


def die(msg: str, code: int = 2) -> None:
    sys.stderr.write(f"[stripe3ds] ERROR: {msg}\n")
    sys.exit(code)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# HTTP transport - async context manager with two interchangeable backends
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _AsyncCtx:
    """Adapts an awaitable response into `async with ... as resp`."""

    __slots__ = ("_awaitable",)

    def __init__(self, awaitable) -> None:
        self._awaitable = awaitable

    async def __aenter__(self):
        resp = await self._awaitable
        self._awaitable = None
        return resp

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        if self._awaitable is not None:  # never awaited (error path) - close it
            try:
                close = getattr(self._awaitable, "close", None)
                if callable(close):
                    close()
                elif hasattr(self._awaitable, "send"):  # bare coroutine
                    self._awaitable.close()
            except Exception:
                pass
            self._awaitable = None
        return False


class ChromeSession:
    """
    Async session exposing get()/post() as async context managers.

    Uses curl_cffi.AsyncSession with browser impersonation when available,
    otherwise falls back to requests.Session executed in a worker thread.
    """

    def __init__(self, impersonate: str = "chrome131", proxies: Optional[dict] = None,
                 timeout: float = 12.0, verify: bool = True) -> None:
        self._impersonate = impersonate
        self._proxies = proxies
        self._timeout = timeout
        self._verify = verify
        self._backend: Optional[str] = None
        self._session = None

    async def __aenter__(self) -> "ChromeSession":
        if USE_CURL_CFFI:
            try:
                from curl_cffi.requests import AsyncSession  # type: ignore
                kwargs: Dict[str, Any] = {
                    "impersonate": self._impersonate,
                    "timeout": self._timeout,
                    "verify": self._verify,
                }
                if self._proxies:
                    kwargs["proxies"] = self._proxies
                self._session = AsyncSession(**kwargs)
                self._backend = "curl_cffi"
                return self
            except Exception as exc:  # pragma: no cover - env dependent
                log(f"curl_cffi unavailable ({exc.__class__.__name__}), falling back to requests")
        try:
            import requests  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "No HTTP backend. Install one of: pip install curl_cffi  |  pip install requests"
            ) from exc
        import requests

        sess = requests.Session()
        sess.headers.update({
            "User-Agent": DEFAULT_UA,
            "Accept": "*/*",
        })
        if self._proxies:
            sess.proxies.update(self._proxies)
        sess.verify = self._verify
        self._session = sess
        self._backend = "requests"
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        sess, self._session = self._session, None
        if sess is None:
            return False
        try:
            import inspect

            aclose = getattr(sess, "aclose", None)
            close = getattr(sess, "close", None)
            target = aclose if callable(aclose) else (close if callable(close) else None)
            if target is not None:
                if inspect.iscoroutinefunction(target):
                    await target()
                else:
                    target()
        except Exception:
            pass
        return False

    def get(self, url: str, **kw):
        return self._request("GET", url, **kw)

    def post(self, url: str, **kw):
        return self._request("POST", url, **kw)

    def _request(self, method: str, url: str, **kw):
        if self._session is None:
            raise RuntimeError("ChromeSession used outside 'async with' block")
        kw.pop("impersonate", None)
        if self._backend == "curl_cffi":
            return _AsyncCtx(self._session.request(method, url, **kw))
        # requests backend: run blocking call in a worker thread
        import functools

        async def _run():
            def _call():
                return self._session.request(method, url, **kw)

            return await asyncio.to_thread(_call)

        return _AsyncCtx(_run())


def build_proxies(proxy: Optional[str]) -> Optional[dict]:
    """`http://user:pass@host:port` or `socks5://host:port` -> requests proxy dict."""
    if not proxy:
        return None
    raw = proxy.strip()
    if "://" not in raw:
        raw = "http://" + raw
    parsed = urlparse(raw)
    if not parsed.hostname:
        raise ValueError(f"unparseable proxy: {proxy!r}")
    scheme = parsed.scheme or "http"
    auth = ""
    if parsed.username:
        auth = f"{parsed.username}:{parsed.password or ''}@"
    netloc = f"{auth}{parsed.hostname}"
    if parsed.port:
        netloc += f":{parsed.port}"
    canonical = f"{scheme}://{netloc}"
    return {"http": canonical, "https": canonical}


def default_profile(args) -> Dict[str, Any]:
    """Browser profile consumed by the resolver (UA / TZ / color depth)."""
    tz = getattr(args, "tz", None)
    if tz is None:
        tz = str(-time.timezone // 60)  # local UTC offset in minutes, e.g. 420 for UTC+7
    return {
        "user_agent": getattr(args, "ua", None) or DEFAULT_UA,
        "tz_offset": str(tz),
        "color_depth": str(getattr(args, "color_depth", None) or 24),
        "impersonate": getattr(args, "impersonate", None) or "chrome131",
    }


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Resolver core (ported from Stripe3Ds/3ds_bypasser.py, self-contained)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class Stripe3DSBypasser:
    """Standalone 3DS resolver for Stripe PaymentIntents / SetupIntents."""

    # â”€â”€ base64url helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    @staticmethod
    def _b64url_encode(data: bytes) -> str:
        return base64.b64encode(data).decode().rstrip("=").replace("+", "-").replace("/", "_")

    @staticmethod
    def _b64url_decode(s: str) -> bytes:
        s = s.replace("-", "+").replace("_", "/")
        s += "=" * (-len(s) % 4)
        return base64.b64decode(s)

    # â”€â”€ 3DS2 native resolution (use_stripe_sdk) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    @classmethod
    async def _resolve_3ds2_sdk(cls, session, next_action: dict, client_secret: str,
                                pk_key: str, profile: Optional[dict] = None) -> Optional[dict]:
        """
        3DS2 native flow:
          1. POST threeDSMethodData to the issuer method URL (device fingerprinting)
          2. Submit threeDSCompInd=Y to Stripe /v1/3ds2/authenticate
          3. If that returns a redirect challenge, follow it
          4. Verify PaymentIntent status
        """
        sdk_data = next_action.get("use_stripe_sdk") or next_action.get("three_ds_2_intent") or {}
        if not isinstance(sdk_data, dict):
            log("3ds2: no sdk payload in next_action")
            return None

        server_trans_id = (
            sdk_data.get("three_ds_server_trans_id")
            or sdk_data.get("three_ds_2_server_trans_id")
        )
        method_url = sdk_data.get("three_ds_method_url")
        pi_id = client_secret.split("_secret_")[0] if "_secret_" in client_secret else None
        ua = (profile or {}).get("user_agent", DEFAULT_UA)

        # Step 1: method URL (best effort, failures here do not block completion)
        if method_url and server_trans_id:
            try:
                method_obj = {
                    "threeDSServerTransID": server_trans_id,
                    "threeDSMethodNotificationURL": "https://hooks.stripe.com/3ds2/method_response",
                }
                payload = urlencode({"threeDSMethodData": cls._b64url_encode(json.dumps(method_obj).encode())})
                async with session.post(
                    method_url,
                    data=payload,
                    headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": ua},
                    timeout=8,
                ) as r:
                    log(f"3ds2: method URL -> HTTP {getattr(r, 'status_code', '?')}")
            except Exception as exc:
                log(f"3ds2: method URL failed ({exc.__class__.__name__}) - continuing")
        else:
            log("3ds2: no method URL / server trans id - skipping fingerprint step")

        # Step 2: authenticate
        browser_info = {
            "threeDSCompInd": "Y",
            "threeDSRequestorChallengeInd": "01",
            "threeDSServerTransID": server_trans_id,
            "browserJavaEnabled": False,
            "browserJavascriptEnabled": True,
            "browserLanguage": "en-US",
            "browserColorDepth": str((profile or {}).get("color_depth", "24")),
            "browserTZ": str((profile or {}).get("tz_offset", "-300")),
            "browserUserAgent": ua,
        }
        source_id = (
            sdk_data.get("three_d_secure_2_source")
            or sdk_data.get("source")
            or sdk_data.get("three_ds_2_intent_id")
            or sdk_data.get("id")
        )
        auth_body = {
            "key": pk_key,
            "source": source_id or pi_id,
            "client_secret": client_secret,
            "three_ds_2_response": json.dumps(browser_info),
            "browser": json.dumps(browser_info),
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": ua,
            "Origin": "https://js.stripe.com",
            "Referer": "https://js.stripe.com/",
        }

        try:
            async with session.post(
                "https://api.stripe.com/v1/3ds2/authenticate",
                data=urlencode(auth_body),
                headers=headers,
                timeout=12,
            ) as r:
                data = r.json() if callable(getattr(r, "json", None)) else getattr(r, "json", None)
                log(f"3ds2: authenticate -> HTTP {getattr(r, 'status_code', '?')}")
        except Exception as exc:
            log(f"3ds2: authenticate transport error ({exc.__class__.__name__}: {exc})")
            data = None

        if isinstance(data, dict):
            if data.get("error"):
                log(f"3ds2: api error {data['error'].get('code') or data['error'].get('type')}")
            status = data.get("status") or data.get("state")
            if status in ("succeeded", "requires_capture"):
                return {"success": True, "status": status, "raw_response": data}
            if status == "requires_action":
                ch = data.get("next_action") or {}
                if isinstance(ch, dict) and ch.get("type") == "redirect_to_url":
                    redirect = (ch.get("redirect_to_url") or {}).get("url")
                    if redirect:
                        log("3ds2: authenticate escalated to redirect challenge")
                        return await cls._resolve_redirect_url(
                            session, redirect, pi_id, client_secret, pk_key, profile
                        )
            if status and status != "requires_action":
                log(f"3ds2: authenticate status={status}")

        # Step 3: authoritative check against the object
        if pi_id:
            return await cls._check_pi_status(session, pi_id, client_secret, pk_key, profile)
        return None

    # â”€â”€ 3DS1 / redirect resolution (redirect_to_url) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    @classmethod
    async def _resolve_redirect_url(cls, session, redirect_url: str, pi_id: Optional[str],
                                    client_secret: str, pk_key: str,
                                    profile: Optional[dict] = None) -> Optional[dict]:
        """
        3DS1 / redirect flow:
          1. GET the Stripe redirect page (hooks.stripe.com/redirect/authenticate/...)
          2. Parse the ACS form (action + hidden inputs: PaReq / MD / TermUrl / CReq)
          3. POST to the ACS, then POST any completion form it returns
          4. Verify PaymentIntent status
        """
        if not redirect_url:
            log("redirect: empty redirect url")
            return None

        ua = (profile or {}).get("user_agent", DEFAULT_UA)
        form_headers = {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": ua}

        def _parse_form(html: str):
            action = None
            m = re.search(r"<form[^>]+action=[\"']([^\"']+)[\"']", html, re.I)
            if m:
                action = m.group(1)
            fields: Dict[str, str] = {}
            for im in re.finditer(r"<input[^>]+>", html, re.I):
                tag = im.group(0)
                nm = re.search(r"name=[\"']([^\"']+)[\"']", tag, re.I)
                vm = re.search(r"value=[\"']([^\"']*)[\"']", tag, re.I)
                if nm:
                    fields[nm.group(1)] = vm.group(1) if vm else ""
            if not action:
                jm = re.search(r"location\.href\s*=\s*[\"']([^\"']+)[\"']", html)
                if jm:
                    action = jm.group(1)
            if not action:
                jm = re.search(r"location\s*=\s*[\"']([^\"']+)[\"']", html)
                if jm:
                    action = jm.group(1)
            return action, fields

        try:
            async with session.get(
                redirect_url,
                headers={"User-Agent": ua, "Accept": "text/html,*/*"},
                timeout=10,
                allow_redirects=True,
            ) as r:
                html = r.text if isinstance(getattr(r, "text", None), str) else (
                    r.text() if callable(getattr(r, "text", None)) else ""
                )
                log(f"redirect: landing -> HTTP {getattr(r, 'status_code', '?')} "
                    f"({len(html)} bytes, url={str(getattr(r, 'url', ''))[:80]})")

            acs_url, acs_fields = _parse_form(html)
            if acs_url and acs_fields:
                log(f"redirect: ACS form -> {acs_url} ({len(acs_fields)} fields)")
                async with session.post(
                    acs_url, data=urlencode(acs_fields), headers=form_headers,
                    timeout=10, allow_redirects=True,
                ) as acs_res:
                    acs_html = acs_res.text if isinstance(getattr(acs_res, "text", None), str) else (
                        acs_res.text() if callable(getattr(acs_res, "text", None)) else ""
                    )
                    log(f"redirect: ACS submit -> HTTP {getattr(acs_res, 'status_code', '?')}")
                    c_url, c_fields = _parse_form(acs_html)
                    if c_url and c_fields:
                        log(f"redirect: completion form -> {c_url} ({len(c_fields)} fields)")
                        async with session.post(
                            c_url, data=urlencode(c_fields), headers=form_headers,
                            timeout=8, allow_redirects=True,
                        ) as ret_res:
                            log(f"redirect: completion -> HTTP {getattr(ret_res, 'status_code', '?')}")
            else:
                log("redirect: no ACS form recovered from landing page")

        except Exception as exc:
            log(f"redirect: transport error ({exc.__class__.__name__}: {exc})")

        return await cls._check_pi_status(session, pi_id, client_secret, pk_key, profile)

    # â”€â”€ object status check â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    @classmethod
    async def _check_pi_status(cls, session, pi_id: Optional[str], client_secret: str,
                               pk_key: str, profile: Optional[dict] = None) -> Optional[dict]:
        if not pi_id or not client_secret:
            return None
        endpoint = "setup_intents" if str(pi_id).startswith("seti_") else "payment_intents"
        url = (f"https://api.stripe.com/v1/{endpoint}/{pi_id}"
               f"?client_secret={client_secret}&key={pk_key}")
        headers = {
            "User-Agent": (profile or {}).get("user_agent", DEFAULT_UA),
            "Accept": "application/json",
            "Origin": "https://js.stripe.com",
        }
        try:
            async with session.get(url, headers=headers, timeout=8) as r:
                data = r.json() if callable(getattr(r, "json", None)) else getattr(r, "json", None)
                if not isinstance(data, dict):
                    return None
                if data.get("error"):
                    log(f"status: api error {data['error'].get('code') or data['error'].get('type')}")
                    return {"success": False, "status": "error", "raw_response": data}
                status = data.get("status")
                log(f"status: {pi_id} -> {status}")
                if status in ("succeeded", "requires_capture"):
                    return {"success": True, "status": status, "raw_response": data}
                return {"success": False, "status": status, "raw_response": data}
        except Exception as exc:
            log(f"status: transport error ({exc.__class__.__name__}: {exc})")
        return None

    # â”€â”€ public entry: resolve next_action on a result dict â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    @classmethod
    async def resolve_3ds(cls, result: dict, proxy_data: Optional[dict] = None,
                          profile: Optional[dict] = None) -> dict:
        raw_res = result.get("raw_response") or {}
        if not isinstance(raw_res, dict):
            return result

        pi = raw_res.get("payment_intent") or raw_res
        if not isinstance(pi, dict):
            return result

        next_action = pi.get("next_action") or raw_res.get("next_action")
        client_secret = pi.get("client_secret") or raw_res.get("client_secret")
        pk_key = result.get("pk_key") or raw_res.get("pk_key") or "pk_live_placeholder"

        if not next_action or not isinstance(next_action, dict) or not client_secret:
            log("resolve: nothing to resolve (no next_action or no client_secret)")
            result.setdefault("3ds_skipped", True)
            return result

        pi_id = pi.get("id") or (
            client_secret.split("_secret_")[0] if "_secret_" in client_secret else None
        )
        act_type = next_action.get("type")
        log(f"resolve: type={act_type} object={pi_id}")

        try:
            async with ChromeSession(
                impersonate=(profile or {}).get("impersonate", "chrome131"),
                proxies=proxy_data,
                timeout=12,
            ) as sess:
                if act_type == "use_stripe_sdk" or "use_stripe_sdk" in next_action:
                    outcome = await cls._resolve_3ds2_sdk(sess, next_action, client_secret, pk_key, profile)
                elif act_type == "redirect_to_url":
                    redirect = (next_action.get("redirect_to_url") or {}).get("url")
                    outcome = await cls._resolve_redirect_url(
                        sess, redirect, pi_id, client_secret, pk_key, profile
                    )
                else:
                    log(f"resolve: unsupported next_action type {act_type!r}")
                    outcome = None

                if outcome and outcome.get("success"):
                    result["success"] = True
                    result["is_live"] = True
                    result["3ds_bypassed"] = True
                    result["3ds_type"] = act_type or "3DS"
                    result["decline_code"] = None
                    result["error"] = None
                    if outcome.get("raw_response"):
                        result["raw_response"] = outcome["raw_response"]
                elif outcome:
                    result["3ds_attempted"] = True
                    result["3ds_type"] = act_type or "3DS"
                    result["3ds_status"] = outcome.get("status", "failed")
                else:
                    result["3ds_attempted"] = True
                    result["3ds_type"] = act_type or "3DS"
                    result["3ds_status"] = "unresolved"
        except Exception as ex:
            result["3ds_error"] = str(ex)[:200]
            log(f"resolve: error {ex}")

        return result


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Shared helpers
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

async def fetch_object(obj_id: str, client_secret: str, pk_key: str,
                       profile: dict, proxy_data: Optional[dict]) -> dict:
    """GET a PaymentIntent/SetupIntents and return its JSON body."""
    endpoint = "setup_intents" if obj_id.startswith("seti_") else "payment_intents"
    url = f"https://api.stripe.com/v1/{endpoint}/{obj_id}?client_secret={client_secret}&key={pk_key}"
    async with ChromeSession(
        impersonate=profile.get("impersonate", "chrome131"),
        proxies=proxy_data,
        timeout=12,
    ) as sess:
        async with sess.get(
            url,
            headers={
                "User-Agent": profile.get("user_agent", DEFAULT_UA),
                "Accept": "application/json",
                "Origin": "https://js.stripe.com",
            },
            timeout=10,
        ) as r:
            data = r.json() if callable(getattr(r, "json", None)) else getattr(r, "json", None)
            if not isinstance(data, dict):
                raise RuntimeError("non-JSON response from Stripe API")
            return data


def _read_stdin_text() -> str:
    """Read stdin as text, tolerant of a UTF-8 BOM (PowerShell pipes emit one)."""
    try:
        data = sys.stdin.buffer.read()
    except AttributeError:
        data = sys.stdin.read().encode("utf-8", errors="replace")
    if isinstance(data, str):
        data = data.encode("utf-8", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


def finalize(payload: dict, out_path: Optional[str]) -> None:
    text = json.dumps(payload, indent=2, default=str)
    sys.stdout.write(text + "\n")
    if out_path:
        try:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            log(f"written: {out_path}")
        except OSError as exc:
            sys.stderr.write(f"[stripe3ds] WARN: could not write {out_path}: {exc}\n")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Subcommand handlers (table-dispatched)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def cmd_auto(args) -> int:
    """Fetch the object, then resolve any pending next_action."""
    profile = default_profile(args)
    proxy_data = build_proxies(args.proxy)
    client_secret = args.client_secret or os.environ.get("STRIPE_CLIENT_SECRET")
    key = args.key or os.environ.get("STRIPE_PK_KEY")
    if not client_secret:
        die("--client-secret required (or env STRIPE_CLIENT_SECRET)")
    if not key:
        die("--key required (or env STRIPE_PK_KEY)")

    async def _run() -> dict:
        try:
            obj = await fetch_object(args.pi_id, client_secret, key, profile, proxy_data)
        except Exception as exc:
            return {"success": False, "stage": "fetch", "error": str(exc)[:300],
                    "pi_id": args.pi_id}
        if obj.get("error"):
            return {"success": False, "stage": "fetch", "pi_id": args.pi_id,
                    "error": obj["error"].get("message", "api error"),
                    "raw_response": obj}
        result = {"success": obj.get("status") in ("succeeded", "requires_capture"),
                  "pi_id": args.pi_id, "pk_key": key, "raw_response": obj}
        if not obj.get("next_action"):
            result["stage"] = "no_next_action"
            result["status"] = obj.get("status")
            return result
        return await Stripe3DSBypasser.resolve_3ds(result, proxy_data, profile)

    payload = asyncio.run(_run())
    payload.setdefault("mode", "auto")
    finalize(payload, args.out)
    return 0 if payload.get("success") else 1


def cmd_resolve(args) -> int:
    """Resolve next_action inside an existing result JSON (payment-suite shape)."""
    profile = default_profile(args)
    try:
        proxy_data = build_proxies(args.proxy)
    except ValueError as exc:
        die(str(exc))
    if args.file == "-":
        raw = _read_stdin_text()
    else:
        try:
            with open(args.file, "rb") as fh:
                raw = fh.read().decode("utf-8-sig", errors="replace")
        except OSError as exc:
            die(f"cannot read {args.file}: {exc}")
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        die(f"invalid JSON in {args.file}: {exc}")
    if not isinstance(result, dict):
        die("input JSON must be an object (result dict)")

    payload = asyncio.run(Stripe3DSBypasser.resolve_3ds(result, proxy_data, profile))
    payload.setdefault("mode", "resolve")
    finalize(payload, args.out)
    return 0 if payload.get("success") else 1


def cmd_status(args) -> int:
    """Read-only status probe for a PaymentIntent / SetupIntent."""
    profile = default_profile(args)
    client_secret = args.client_secret or os.environ.get("STRIPE_CLIENT_SECRET")
    key = args.key or os.environ.get("STRIPE_PK_KEY")
    if not client_secret:
        die("--client-secret required (or env STRIPE_CLIENT_SECRET)")
    if not key:
        die("--key required (or env STRIPE_PK_KEY)")
    proxy_data = build_proxies(args.proxy)

    async def _run() -> dict:
        try:
            obj = await fetch_object(args.pi_id, client_secret, key, profile, proxy_data)
        except Exception as exc:
            return {"success": False, "error": str(exc)[:300], "pi_id": args.pi_id}
        if obj.get("error"):
            return {"success": False, "pi_id": args.pi_id,
                    "error": obj["error"].get("message", "api error"), "raw_response": obj}
        status = obj.get("status")
        return {"success": status in ("succeeded", "requires_capture"),
                "pi_id": args.pi_id, "status": status,
                "next_action": obj.get("next_action"), "raw_response": obj}

    payload = asyncio.run(_run())
    payload.setdefault("mode", "status")
    finalize(payload, args.out)
    return 0 if payload.get("success") else 1


def cmd_method(args) -> int:
    """Standalone 3DS2 method-URL POST (device fingerprinting step)."""
    profile = default_profile(args)
    proxy_data = build_proxies(args.proxy)
    method_obj = {
        "threeDSServerTransID": args.server_trans_id,
        "threeDSMethodNotificationURL": (
            args.notify_url or "https://hooks.stripe.com/3ds2/method_response"
        ),
    }
    body = urlencode({"threeDSMethodData": Stripe3DSBypasser._b64url_encode(
        json.dumps(method_obj).encode())})

    async def _run() -> dict:
        try:
            async with ChromeSession(
                impersonate=profile.get("impersonate", "chrome131"),
                proxies=proxy_data, timeout=10,
            ) as sess:
                async with sess.post(
                    args.method_url,
                    data=body,
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "User-Agent": profile.get("user_agent", DEFAULT_UA),
                    },
                    timeout=8,
                ) as r:
                    txt = r.text if isinstance(getattr(r, "text", None), str) else ""
                    return {"success": 200 <= int(getattr(r, "status_code", 0) or 0) < 400,
                            "status_code": getattr(r, "status_code", None),
                            "url": str(getattr(r, "url", "")),
                            "body_preview": txt[:300]}
        except Exception as exc:
            return {"success": False, "error": str(exc)[:300]}

    payload = asyncio.run(_run())
    payload.setdefault("mode", "method")
    finalize(payload, args.out)
    return 0 if payload.get("success") else 1


HANDLERS = {
    "auto": cmd_auto,
    "resolve": cmd_resolve,
    "status": cmd_status,
    "method": cmd_method,
}


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# CLI
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="stripe3ds.py",
        description="EMV 3-D Secure 2.x / 3DS1 PaymentIntent authentication resolution engine.",
        epilog=(
            "examples:\n"
            "  python stripe3ds.py auto --pi-id pi_1ABC --client-secret pi_1ABC_secret_X --key pk_test_X\n"
            "  python stripe3ds.py resolve --file result.json --proxy http://user:pass@host:8080\n"
            "  python stripe3ds.py status  --pi-id pi_1ABC --client-secret pi_1ABC_secret_X --key pk_test_X\n"
            "  python stripe3ds.py method  --method-url https://acs.example/method --server-trans-id UUID\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--version", action="version", version=f"stripe3ds {__version__}")
    p.add_argument("-v", "--verbose", action="store_true", help="progress logs to stderr")
    p.add_argument("--no-impersonation", action="store_true",
                   help="force the plain requests backend (skip curl_cffi)")

    # same flags accepted after MODE too (SUPPRESS so subparser defaults
    # never clobber a value already set before MODE)
    gflags = argparse.ArgumentParser(add_help=False)
    gflags.add_argument("-v", "--verbose", action="store_true", default=argparse.SUPPRESS,
                        help="progress logs to stderr")
    gflags.add_argument("--no-impersonation", action="store_true", default=argparse.SUPPRESS,
                        help="force the plain requests backend (skip curl_cffi)")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--proxy", help="proxy URL, e.g. http://user:pass@host:8080 or socks5://host:1080")
    common.add_argument("--ua", help="browser User-Agent for profile fields")
    common.add_argument("--tz", help="browserTZ offset in minutes (default: local UTC offset)")
    common.add_argument("--color-depth", dest="color_depth", default=24, help="browserColorDepth (default 24)")
    common.add_argument("--impersonate", default="chrome131",
                        help="curl_cffi TLS impersonate target (default chrome131)")
    common.add_argument("--out", help="also write the JSON result to this file")

    auth = argparse.ArgumentParser(add_help=False)
    auth.add_argument("--pi-id", required=True, dest="pi_id",
                      help="PaymentIntent id (pi_...) or SetupIntent id (seti_...)")
    auth.add_argument("--client-secret", dest="client_secret",
                      help="client_secret (or env STRIPE_CLIENT_SECRET)")
    auth.add_argument("--key", help="publishable key pk_... (or env STRIPE_PK_KEY)")

    sub = p.add_subparsers(dest="mode", metavar="MODE")

    s_auto = sub.add_parser("auto", parents=[common, auth, gflags],
                            help="fetch object then resolve pending next_action")
    s_auto.set_defaults(func=HANDLERS["auto"])

    s_res = sub.add_parser("resolve", parents=[common, gflags],
                           help="resolve next_action inside a result JSON file ('-' = stdin)")
    s_res.add_argument("--file", "-f", required=True, help="path to result JSON, or '-' for stdin")
    s_res.set_defaults(func=HANDLERS["resolve"])

    s_st = sub.add_parser("status", parents=[common, auth, gflags],
                          help="read-only PaymentIntent/SetupIntent status probe")
    s_st.set_defaults(func=HANDLERS["status"])

    s_me = sub.add_parser("method", parents=[common, gflags],
                          help="POST threeDSMethodData to an issuer method URL")
    s_me.add_argument("--method-url", required=True, dest="method_url",
                      help="three_ds_method_url from next_action")
    s_me.add_argument("--server-trans-id", required=True, dest="server_trans_id",
                      help="threeDS server transaction id (UUID)")
    s_me.add_argument("--notify-url", dest="notify_url",
                      help="threeDSMethodNotificationURL override")
    s_me.set_defaults(func=HANDLERS["method"])

    return p


def main(argv=None) -> int:
    global VERBOSE, USE_CURL_CFFI
    parser = build_parser()
    args = parser.parse_args(argv)

    if not getattr(args, "mode", None):
        parser.print_help(sys.stderr)
        return 2

    VERBOSE = bool(getattr(args, "verbose", False))
    USE_CURL_CFFI = not bool(getattr(args, "no_impersonation", False))

    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        sys.stderr.write("\n[stripe3ds] interrupted\n")
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())

