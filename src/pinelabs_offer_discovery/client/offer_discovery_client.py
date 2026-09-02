from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from ..config.environments import (
    OFFER_DISCOVERY_PATH,
    resolve_base_url,
    with_environment_defaults,
)
from ..types.types import (
    OfferDiscoveryClientConfig,
    OfferDiscoveryLogger,
    OfferDiscoveryOptions,
    OfferDiscoveryRequest,
    OfferDiscoveryResponse,
)
from ..utils.errors import OfferDiscoveryError, OfferDiscoveryNetworkError
from ..utils.http_helpers import request_with_retry
from ..utils.payloads import build_request_payload, parse_response
from .auth_manager import AuthManager


class OfferDiscoveryClient:
    """Pine Labs Online Offer Discovery client.

    Calls `POST /api/affordability/v2/offer/discovery` against the configured
    environment and returns normalized offer data.

    The consuming system supplies `merchantId` plus either
    `clientId`/`clientSecret` (automatically exchanged and cached) or a
    pre-minted `accessToken`.
    """

    def __init__(self, config: OfferDiscoveryClientConfig) -> None:
        merchant_id = str(config.merchantId or "").strip()
        if not merchant_id or merchant_id.lower() == "null":
            raise OfferDiscoveryError(
                "OFFER_DISCOVERY_CONFIG_ERROR",
                "merchantId is required",
                0,
            )
        config.merchantId = merchant_id
        self._config = with_environment_defaults(config)
        self._base_url = resolve_base_url(self._config.env)
        self._owns_http = self._config.http_client is None
        self._http: httpx.Client = self._config.http_client or httpx.Client()
        self._logger: Optional[OfferDiscoveryLogger] = self._config.logger
        self._auth = AuthManager(self._config, self._base_url, self._http, self._logger)

    @classmethod
    def create(cls, config: OfferDiscoveryClientConfig) -> "OfferDiscoveryClient":
        return cls(config)

    def discover_offers(
        self,
        request: OfferDiscoveryRequest,
        options: Optional[OfferDiscoveryOptions] = None,
    ) -> OfferDiscoveryResponse:
        """Discover affordability offers for the supplied order + product details.

        Args:
            request: Order amount, product details, optional future_date and tenure.
            options: Per-request overrides for Request-ID / access token.

        Returns:
            `OfferDiscoveryResponse` containing normalized offers and the raw payload.
        """
        body = build_request_payload(request)
        options = options or OfferDiscoveryOptions()

        headers = self._build_headers(options)
        url = f"{self._base_url.rstrip('/')}{OFFER_DISCOVERY_PATH}"

        try:
            response = request_with_retry(
                self._http,
                "POST",
                url,
                headers=headers,
                json=body,
                timeout_ms=self._config.requestTimeoutMs,
                logger=self._logger,
                max_retries=self._config.maxRetries,
                initial_retry_delay_ms=self._config.initialRetryDelayMs,
            )
        except Exception as exc:
            if isinstance(exc, httpx.HTTPError):
                raise OfferDiscoveryNetworkError(f"Network error calling offer discovery: {exc}", exc) from exc
            if isinstance(exc, TimeoutError):
                raise OfferDiscoveryNetworkError(str(exc), exc) from exc
            raise

        if response.status_code >= 400:
            try:
                err_body = response.json()
            except Exception:
                err_body = {"error": {"code": "OFFER_DISCOVERY_INTERNAL_ERROR", "message": f"HTTP {response.status_code}"}}
            raise OfferDiscoveryError.from_response(response.status_code, err_body)

        try:
            payload = response.json()
        except Exception as exc:
            raise OfferDiscoveryError(
                "OFFER_DISCOVERY_INVALID_RESPONSE",
                "Offer discovery response was not valid JSON",
                response.status_code,
                {"raw": response.text},
            ) from exc

        offers = parse_response(payload)
        raw = payload if isinstance(payload, dict) else {"data": payload}
        return OfferDiscoveryResponse(offers=offers, raw=raw)

    def close(self) -> None:
        if self._owns_http:
            try:
                self._http.close()
            except Exception:
                pass

    def __enter__(self) -> "OfferDiscoveryClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ── Internal ─────────────────────────────────────────────

    def _build_headers(self, options: OfferDiscoveryOptions) -> Dict[str, str]:
        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        request_id = (options.requestId or "").strip()
        if request_id:
            headers["Request-ID"] = request_id

        headers["Merchant-ID"] = self._config.merchantId

        configured_token = options.accessToken if options.accessToken is not None else self._config.accessToken
        access_token = str(configured_token or "").strip()
        if access_token and access_token.lower() != "null":
            headers["Authorization"] = f"Bearer {access_token}"
        else:
            headers["Authorization"] = f"Bearer {self._auth.get_access_token()}"

        return headers
