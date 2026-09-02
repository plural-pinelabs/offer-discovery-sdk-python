"""Unit tests for the Pine Labs Online Offer Discovery SDK (Python)."""
from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
import pytest

from pinelabs_offer_discovery import (
    Amount,
    Offer,
    OfferDiscoveryClient,
    OfferDiscoveryClientConfig,
    OfferDiscoveryEnvironment,
    OfferDiscoveryError,
    OfferDiscoveryNetworkError,
    OfferDiscoveryOptions,
    OfferDiscoveryRequest,
    ProductAmount,
    ProductDetail,
    build_request_payload,
    parse_response,
)
from pinelabs_offer_discovery.utils.errors import OfferDiscoveryValidationError


# ── Helpers ─────────────────────────────────────────────────────────


def _request() -> OfferDiscoveryRequest:
    return OfferDiscoveryRequest(
        order_amount=Amount(currency="INR", value=14997000),
        product_details=[
            ProductDetail(
                product_code="SAMSUNG_BRAND-3",
                product_amount=ProductAmount(value=14997000, currency="INR"),
            )
        ],
        future_date="2026-09-09",
    )


class _MockTransport(httpx.BaseTransport):
    """Minimal transport that captures requests and returns canned responses."""

    def __init__(
        self,
        responder,
        *,
        expected_path: str = "/api/affordability/v2/offer/discovery",
        status: int = 200,
    ) -> None:
        self._responder = responder
        self._expected_path = expected_path
        self._status = status
        self.requests: List[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = json.loads(request.content.decode() or "{}")
        payload = self._responder(body, request)
        if isinstance(payload, httpx.Response):
            return payload
        return httpx.Response(self._status, json=payload)


# ── Payload / parsing ────────────────────────────────────────────────


def test_build_request_payload_serializes_full_request() -> None:
    payload = build_request_payload(_request())

    assert payload == {
        "order_amount": {"currency": "INR", "value": 14997000},
        "product_details": [
            {
                "product_code": "SAMSUNG_BRAND-3",
                "product_amount": {"value": 14997000, "currency": "INR"},
            }
        ],
        "future_date": "2026-09-09",
        "tenure": {"tenure_id": "7"},
    }


def test_build_request_payload_injects_fixed_tenure_when_optional_fields_are_absent() -> None:
    payload = build_request_payload(
        OfferDiscoveryRequest(
            order_amount=Amount(currency="INR", value=100),
            product_details=[
                ProductDetail(product_code="SKU1", product_amount=ProductAmount(value=100, currency="INR"))
            ],
        )
    )
    assert "future_date" not in payload
    assert payload["tenure"] == {"tenure_id": "7"}


def test_build_request_payload_preserves_multiple_products_and_paise_values() -> None:
    payload = build_request_payload(
        OfferDiscoveryRequest(
            order_amount=Amount(currency="INR", value=9999999),
            product_details=[
                ProductDetail(
                    product_code="SKU-1",
                    product_amount=ProductAmount(value=1234567, currency="INR"),
                ),
                ProductDetail(
                    product_code="SKU-2",
                    product_amount=ProductAmount(value=7654321, currency="INR"),
                ),
            ],
        )
    )

    assert payload["product_details"] == [
        {"product_code": "SKU-1", "product_amount": {"value": 1234567, "currency": "INR"}},
        {"product_code": "SKU-2", "product_amount": {"value": 7654321, "currency": "INR"}},
    ]


def test_validate_request_rejects_negative_amount() -> None:
    with pytest.raises(OfferDiscoveryValidationError):
        build_request_payload(
            OfferDiscoveryRequest(
                order_amount=Amount(currency="INR", value=-1),
                product_details=[ProductDetail(product_code="X", product_amount=ProductAmount(value=100, currency="INR"))],
            )
        )


def test_validate_request_rejects_empty_products() -> None:
    with pytest.raises(OfferDiscoveryValidationError):
        build_request_payload(OfferDiscoveryRequest(order_amount=Amount(currency="INR", value=100), product_details=[]))


def test_parse_response_top_level_array() -> None:
    offers = parse_response([{"offer_id": "A"}, {"offer_id": "B"}])
    assert [o.offer_id for o in offers] == ["A", "B"]
    assert all(isinstance(o, Offer) for o in offers)


def test_parse_response_data_envelope() -> None:
    offers = parse_response({"data": [{"offer_id": "A"}]})
    assert [o.offer_id for o in offers] == ["A"]


def test_parse_response_offers_envelope() -> None:
    offers = parse_response({"offers": [{"offer_id": "offer_1", "tenure_id": "7"}]})
    assert offers[0].offer_id == "offer_1"
    assert offers[0].tenure_id == "7"


def test_parse_response_nested_data_offers() -> None:
    offers = parse_response({"data": {"offers": [{"offer_id": "nested"}]}})
    assert [o.offer_id for o in offers] == ["nested"]


def test_parse_response_amounts_normalized() -> None:
    offers = parse_response(
        {"data": [{"monthly_installment": {"value": 4999, "currency": "INR"}, "interest_rate": "12.5"}]}
    )
    assert offers[0].monthly_installment == Amount(value=4999, currency="INR")
    assert offers[0].interest_rate == 12.5


# ── Environment resolution ───────────────────────────────────────────


def test_resolve_base_url_for_each_environment() -> None:
    from pinelabs_offer_discovery import resolve_base_url, resolve_environment

    assert resolve_base_url(OfferDiscoveryEnvironment.UAT) == "https://pluraluat.v2.pinepg.in"
    assert resolve_base_url(OfferDiscoveryEnvironment.PROD) == "https://api.pluralpay.in"
    with pytest.raises(ValueError, match="UAT or OfferDiscoveryEnvironment.PROD"):
        resolve_environment("DEV")


# ── HTTP integration via mock transport ──────────────────────────────


def test_discover_offers_sends_correct_headers_uat(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = _MockTransport(lambda body, req: {"data": []})

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.UAT,
            merchantId="user-merchant",
            accessToken="user-token",
        )
    )
    try:
        client.discover_offers(_request(), OfferDiscoveryOptions(requestId="ARELLI_Port Myrtice"))
    finally:
        client.close()

    assert len(transport.requests) == 1
    request = transport.requests[0]
    assert request.url.path == "/api/affordability/v2/offer/discovery"
    assert request.url.host == "pluraluat.v2.pinepg.in"
    assert request.headers["Request-ID"] == "ARELLI_Port Myrtice"
    assert request.headers["Merchant-ID"] == "user-merchant"
    assert request.headers["Authorization"] == "Bearer user-token"
    assert request.headers["Content-Type"] == "application/json"
    body = json.loads(request.content.decode())
    assert body["order_amount"] == {"currency": "INR", "value": 14997000}
    assert body["tenure"] == {"tenure_id": "7"}


def test_discover_offers_attaches_bearer_token_and_merchant_for_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = _MockTransport(lambda body, req: {"offers": []})

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.PROD,
            merchantId="000000",
            accessToken="widget-token",
        )
    )
    try:
        client.discover_offers(_request())
    finally:
        client.close()

    request = transport.requests[0]
    assert request.url.host == "api.pluralpay.in"
    assert request.headers["Merchant-ID"] == "000000"
    assert request.headers["Authorization"] == "Bearer widget-token"


@pytest.mark.parametrize(
    ("env", "expected_host"),
    [
        (OfferDiscoveryEnvironment.UAT, "pluraluat.v2.pinepg.in"),
        (OfferDiscoveryEnvironment.PROD, "api.pluralpay.in"),
    ],
)
def test_discover_offers_exchanges_and_caches_client_credentials(
    monkeypatch: pytest.MonkeyPatch,
    env: OfferDiscoveryEnvironment,
    expected_host: str,
) -> None:
    def responder(body, request):
        if request.url.path == "/api/auth/v1/token":
            assert body == {
                "grant_type": "client_credentials",
                "client_id": "offer-client",
                "client_secret": "offer-secret",
            }
            return {"data": {"access_token": "cached-access-token", "expires_in": 3600}}
        return {"offers": []}

    transport = _MockTransport(responder)
    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=env,
            merchantId="000000",
            clientId="offer-client",
            clientSecret="offer-secret",
        )
    )
    try:
        client.discover_offers(_request())
        client.discover_offers(_request())
    finally:
        client.close()

    assert [request.url.path for request in transport.requests] == [
        "/api/auth/v1/token",
        "/api/affordability/v2/offer/discovery",
        "/api/affordability/v2/offer/discovery",
    ]
    discovery_requests = transport.requests[1:]
    assert all(request.url.host == expected_host for request in transport.requests)
    assert all(request.headers["Authorization"] == "Bearer cached-access-token" for request in discovery_requests)
    assert all(request.headers["Merchant-ID"] == "000000" for request in discovery_requests)


@pytest.mark.parametrize("env", [OfferDiscoveryEnvironment.UAT, OfferDiscoveryEnvironment.PROD])
def test_discover_offers_requires_credentials_or_access_token(
    env: OfferDiscoveryEnvironment,
) -> None:
    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(env=env, merchantId="000000")
    )
    try:
        with pytest.raises(OfferDiscoveryError) as excinfo:
            client.discover_offers(_request())
        assert excinfo.value.code == "OFFER_DISCOVERY_CONFIG_ERROR"
    finally:
        client.close()


@pytest.mark.parametrize("env", [OfferDiscoveryEnvironment.UAT, OfferDiscoveryEnvironment.PROD])
def test_client_creation_requires_user_supplied_merchant_id(env: OfferDiscoveryEnvironment) -> None:
    with pytest.raises(OfferDiscoveryError) as excinfo:
        OfferDiscoveryClient.create(
            OfferDiscoveryClientConfig(env=env, merchantId="", accessToken="widget-token")
        )
    assert excinfo.value.code == "OFFER_DISCOVERY_CONFIG_ERROR"


def test_discover_offers_normalizes_response_and_preserves_raw(monkeypatch: pytest.MonkeyPatch) -> None:
    sample_payload = {
        "data": {
            "offers": [
                {
                    "offer_id": "OFFER-1",
                    "tenure_id": "7",
                    "tenure_months": 7,
                    "interest_rate": 13.5,
                    "monthly_installment": {"value": 234000, "currency": "INR"},
                    "bank_name": "HDFC",
                    "product_code": "SAMSUNG_BRAND-3",
                }
            ],
            "request_id": "abc",
        }
    }
    transport = _MockTransport(lambda body, req: sample_payload)

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.UAT,
            merchantId="user-merchant",
            accessToken="user-token",
        )
    )
    try:
        response = client.discover_offers(_request())
    finally:
        client.close()

    assert len(response.offers) == 1
    offer = response.offers[0]
    assert offer.offer_id == "OFFER-1"
    assert offer.tenure_id == "7"
    assert offer.tenure_months == 7
    assert offer.interest_rate == 13.5
    assert offer.monthly_installment == Amount(value=234000, currency="INR")
    assert offer.bank_name == "HDFC"
    assert offer.product_code == "SAMSUNG_BRAND-3"
    assert response.raw["data"]["request_id"] == "abc"


def test_discover_offers_raises_on_4xx(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = _MockTransport(
        lambda body, req: httpx.Response(
            400, json={"error": {"code": "BAD_REQUEST", "message": "Invalid order_amount"}}
        ),
        status=400,
    )

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.UAT,
            merchantId="user-merchant",
            accessToken="user-token",
            maxRetries=0,
        )
    )
    try:
        with pytest.raises(OfferDiscoveryError) as excinfo:
            client.discover_offers(_request())
        assert excinfo.value.http_status == 400
        assert excinfo.value.code == "BAD_REQUEST"
    finally:
        client.close()


def test_discover_offers_retries_5xx_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    call_count = {"n": 0}

    def responder(body: Dict[str, Any], request: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        if call_count["n"] < 2:
            return httpx.Response(503, json={"error": {"code": "DOWN", "message": "Try again"}})
        return httpx.Response(200, json={"data": [{"offer_id": "after_retry"}]})

    transport = _MockTransport(responder, status=503)

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.UAT,
            merchantId="user-merchant",
            accessToken="user-token",
            maxRetries=2,
            initialRetryDelayMs=1,
        )
    )
    try:
        response = client.discover_offers(_request())
    finally:
        client.close()

    assert call_count["n"] == 2
    assert response.offers[0].offer_id == "after_retry"


def test_per_request_access_token_overrides_config(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = _MockTransport(lambda body, req: {"data": []})

    real_client = httpx.Client

    def _patched(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("httpx.Client", _patched)

    client = OfferDiscoveryClient.create(
        OfferDiscoveryClientConfig(
            env=OfferDiscoveryEnvironment.PROD,
            merchantId="user-merchant",
            accessToken="config-token",
            maxRetries=0,
        )
    )
    try:
        client.discover_offers(_request(), OfferDiscoveryOptions(accessToken="per-request-token"))
    finally:
        client.close()

    assert transport.requests[0].headers["Authorization"] == "Bearer per-request-token"


def test_per_request_options_do_not_accept_merchant_id() -> None:
    with pytest.raises(TypeError, match="merchantId"):
        OfferDiscoveryOptions(merchantId="override-merchant")  # type: ignore[call-arg]
