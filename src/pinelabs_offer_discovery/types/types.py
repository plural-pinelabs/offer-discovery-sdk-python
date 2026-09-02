from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..config.environments import OfferDiscoveryEnvironment


@dataclass
class Amount:
    """Money amount expressed in the smallest unit for the currency.

    For INR this is paise, so Rs 14,999 is represented as `value=1499900`.
    """

    value: int
    currency: str


@dataclass
class ProductAmount:
    """Money amount for a single product line."""

    value: int
    currency: str


@dataclass
class ProductDetail:
    """A product presented to the affordability/offer discovery API."""

    product_code: str
    product_amount: ProductAmount


@dataclass
class OfferDiscoveryRequest:
    """Input payload for `OfferDiscoveryClient.discover_offers`.

    Mirrors the request body accepted by
    `POST /api/affordability/v2/offer/discovery`.
    """

    order_amount: Amount
    product_details: List[ProductDetail]
    future_date: Optional[str] = None


@dataclass
class OfferDiscoveryOptions:
    """Per-request options for `OfferDiscoveryClient.discover_offers`.

    `requestId` overrides the auto-generated `Request-ID` header.
    `accessToken` overrides the configured short-lived widget token (the SDK
    sends it as `Authorization: Bearer`). Merchant-ID always comes from the
    required client configuration.
    """

    requestId: Optional[str] = None
    accessToken: Optional[str] = None


@dataclass
class Offer:
    """A single affordability offer returned by the discovery API.

    The shape is intentionally permissive; the raw payload is preserved in
    `raw` for fields not modelled explicitly.
    """

    offer_id: Optional[str] = None
    offer_type: Optional[str] = None
    tenure_id: Optional[str] = None
    tenure_months: Optional[int] = None
    interest_rate: Optional[float] = None
    monthly_installment: Optional[Amount] = None
    down_payment: Optional[Amount] = None
    total_amount: Optional[Amount] = None
    product_code: Optional[str] = None
    bank_name: Optional[str] = None
    issuer_name: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OfferDiscoveryResponse:
    """Normalized wrapper around the offer discovery API response.

    The discovery API may return either a top-level list of offers, a
    `{data: [...]}` envelope, or a richer `{offers: [...], ...}` payload.
    The SDK exposes both the normalized `offers` list and the full `raw`
    response for forward compatibility.
    """

    offers: List[Offer] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OfferDiscoveryLogger:
    """No-op logger protocol used for request and retry diagnostics.

    Subclass and override the methods to receive diagnostics. All methods
    are optional and silently ignored if they raise.
    """

    def debug(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        return None

    def info(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        return None

    def error(self, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        return None


@dataclass
class OfferDiscoveryClientConfig:
    """Configuration required to construct an `OfferDiscoveryClient` instance.

    `merchantId` is required and always supplied by the consuming system.
    Configure `clientId` and `clientSecret`; the SDK
      exchanges them at `/api/auth/v1/token`, caches the result, and sends
      `Authorization: Bearer <accessToken>`. A pre-minted `accessToken` may
      be supplied instead.
    """

    merchantId: str
    env: Optional[OfferDiscoveryEnvironment] = OfferDiscoveryEnvironment.PROD
    clientId: Optional[str] = None
    clientSecret: Optional[str] = None
    accessToken: Optional[str] = None
    requestTimeoutMs: Optional[int] = None
    maxRetries: Optional[int] = None
    initialRetryDelayMs: Optional[int] = None
    logger: Optional[OfferDiscoveryLogger] = None
    http_client: Optional[Any] = None
