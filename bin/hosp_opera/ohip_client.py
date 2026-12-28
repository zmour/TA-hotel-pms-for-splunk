"""OHIP Business Events polling client.

Sources (consulted 2026-11-18, see docs/API_FACTS.md section 1):
- Polling API: https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/t_polling_api.htm
  max 20 events per call, max 300 requests/minute per gateway, x-hotelId header,
  dedicated polling external system code.
- OAuth (OCIM client credentials): POST {gateway}/oauth/v1/tokens with Basic auth,
  x-app-key and enterpriseId headers, grant_type=client_credentials and scope.
  https://docs.oracle.com/en/cloud/paas/application-integration/hospitality-adapter/troubleshoot-other-generic-errors.html
- x-app-key on every API call:
  https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/c_authenticating_to_oracle_hospitality_property_apis_ocim.htm
"""

from __future__ import annotations

import base64
import collections
import time
from collections.abc import Iterator
from typing import Any, Callable
from urllib.parse import quote

import requests

MAX_EVENTS_PER_CALL = 20
DOC_MAX_REQUESTS_PER_MINUTE = 300
# UNVERIFIED: token lifetime is not documented on the pages read; the response
# expires_in is used when present, otherwise this fallback.
DEFAULT_TOKEN_TTL_SECONDS = 3600
TOKEN_REFRESH_MARGIN_SECONDS = 60
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def build_proxy_url(settings: dict | None) -> str | None:
    """Proxy URL from the add-on's Configuration > Proxy tab (UCC proxyTab fields), or None when disabled."""
    s = settings or {}
    if str(s.get("proxy_enabled", "0")).lower() not in ("1", "true") or not s.get("proxy_url"):
        return None
    scheme = s.get("proxy_type") or "http"
    if str(s.get("proxy_rdns", "0")).lower() in ("1", "true") and scheme in ("socks4", "socks5"):
        scheme += "a" if scheme == "socks4" else "h"  # resolve DNS through the proxy
    auth = ""
    if s.get("proxy_username"):
        auth = f"{quote(s['proxy_username'], safe='')}:{quote(s.get('proxy_password') or '', safe='')}@"
    port = f":{s['proxy_port']}" if s.get("proxy_port") else ""
    return f"{scheme}://{auth}{s['proxy_url']}{port}"


class OHIPError(Exception):
    """Raised when OHIP returns a non-retryable error or retries are exhausted."""


class RateLimiter:
    """Sliding one-minute window limiter (client-side, per gateway)."""

    def __init__(
        self,
        max_per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 1 <= max_per_minute <= DOC_MAX_REQUESTS_PER_MINUTE:
            raise ValueError(f"max_per_minute must be within 1..{DOC_MAX_REQUESTS_PER_MINUTE}")
        self.max_per_minute = max_per_minute
        self._clock = clock
        self._sleep = sleep
        self._calls: collections.deque[float] = collections.deque()

    def acquire(self) -> None:
        now = self._clock()
        while self._calls and now - self._calls[0] >= 60:
            self._calls.popleft()
        if len(self._calls) >= self.max_per_minute:
            wait = 60 - (now - self._calls[0])
            if wait > 0:
                self._sleep(wait)
            now = self._clock()
            while self._calls and now - self._calls[0] >= 60:
                self._calls.popleft()
        self._calls.append(now)


class OHIPClient:
    def __init__(
        self,
        gateway_url: str,
        client_id: str,
        client_secret: str,
        app_key: str,
        enterprise_id: str,
        scope: str,
        *,
        max_requests_per_minute: int = 250,
        http_method: str = "GET",
        timeout: float = 30.0,
        max_retries: int = 5,
        session: requests.Session | None = None,
        proxy_url: str | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not gateway_url.startswith("https://"):
            raise ValueError("gateway_url must use https")
        if http_method not in ("GET", "POST"):
            raise ValueError("http_method must be GET or POST")
        self.gateway_url = gateway_url.rstrip("/")
        self._client_id = client_id
        self._client_secret = client_secret
        self._app_key = app_key
        self._enterprise_id = enterprise_id
        self._scope = scope
        self.http_method = http_method
        self.timeout = timeout
        self.max_retries = max_retries
        self._session = session or requests.Session()
        if proxy_url:
            self._session.proxies.update({"http": proxy_url, "https": proxy_url})
        self._clock = clock
        self._sleep = sleep
        self._limiter = RateLimiter(max_requests_per_minute, clock=clock, sleep=sleep)
        self._token: str | None = None
        self._token_expiry = 0.0
        self.stats = {"requests": 0, "retries": 0, "throttled": 0, "token_refreshes": 0}

    # -- authentication -------------------------------------------------
    def _fetch_token(self) -> None:
        basic = base64.b64encode(f"{self._client_id}:{self._client_secret}".encode()).decode()
        headers = {
            "Authorization": f"Basic {basic}",
            "x-app-key": self._app_key,
            "enterpriseId": self._enterprise_id,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = {"grant_type": "client_credentials", "scope": self._scope}
        resp = self._send("POST", f"{self.gateway_url}/oauth/v1/tokens", headers, data=data, auth_call=True)
        payload = resp.json()
        token = payload.get("access_token")
        if not token:
            raise OHIPError("OHIP token response has no access_token")
        ttl = float(payload.get("expires_in") or DEFAULT_TOKEN_TTL_SECONDS)
        self._token = token
        self._token_expiry = self._clock() + ttl
        self.stats["token_refreshes"] += 1

    def _bearer(self) -> str:
        if self._token is None or self._clock() >= self._token_expiry - TOKEN_REFRESH_MARGIN_SECONDS:
            self._fetch_token()
        return f"Bearer {self._token}"

    # -- transport ------------------------------------------------------
    def _send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        *,
        data: dict[str, str] | None = None,
        auth_call: bool = False,
    ) -> requests.Response:
        attempt = 0
        refreshed_after_401 = False
        while True:
            self._limiter.acquire()
            self.stats["requests"] += 1
            resp = self._session.request(method, url, headers=headers, data=data, timeout=self.timeout)
            if resp.status_code < 400:
                return resp
            if resp.status_code == 401 and not auth_call and not refreshed_after_401:
                refreshed_after_401 = True
                self._token = None
                headers = {**headers, "Authorization": self._bearer()}
                continue
            if resp.status_code in RETRYABLE_STATUS and attempt < self.max_retries:
                attempt += 1
                self.stats["retries"] += 1
                if resp.status_code == 429:
                    self.stats["throttled"] += 1
                self._sleep(self._retry_delay(resp, attempt))
                continue
            raise OHIPError(f"OHIP {method} {_redact(url)} failed with HTTP {resp.status_code}")

    @staticmethod
    def _retry_delay(resp: requests.Response, attempt: int) -> float:
        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), 300.0)
            except ValueError:
                pass
        return float(min(2**attempt, 60))

    # -- business events ------------------------------------------------
    def fetch_business_events(self, ext_system_code: str, hotel_id: str) -> list[dict[str, Any]]:
        """One FetchBusinessEvents call (at most 20 events)."""
        url = (
            f"{self.gateway_url}/int/v1/externalSystem/{quote(ext_system_code, safe='')}"
            f"/hotels/{quote(hotel_id, safe='')}/businessEvents"
        )
        headers = {
            "Authorization": self._bearer(),
            "x-app-key": self._app_key,
            "x-hotelId": hotel_id,
            "Accept": "application/json",
        }
        resp = self._send(self.http_method, url, headers)
        if not resp.content:
            return []
        body = resp.json()
        # Structure per "Interpreting the Event": businessEventData -> [ {businessEvent, businessEventId} ]
        events = body.get("businessEventData") if isinstance(body, dict) else None
        return [e for e in (events or []) if isinstance(e, dict)]

    def iter_business_events(
        self, ext_system_code: str, hotel_id: str, max_calls: int = 500
    ) -> Iterator[list[dict[str, Any]]]:
        """Yield batches until a batch is smaller than the documented maximum."""
        for _ in range(max_calls):
            batch = self.fetch_business_events(ext_system_code, hotel_id)
            if batch:
                yield batch
            if len(batch) < MAX_EVENTS_PER_CALL:
                return


def _redact(url: str) -> str:
    return url.split("?", 1)[0]
