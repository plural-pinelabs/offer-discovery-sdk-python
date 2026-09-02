"""Pine Labs Online Offer Discovery SDK — Python.

Calls Pinepg's affordability/offer discovery API and returns normalized offer
data. Mirrors the conventions of `pinelabs-online-p3p-client-sdk`.
"""
from .client import OfferDiscoveryClient
from .config import (
    DEFAULT_ENVIRONMENT,
    OFFER_DISCOVERY_PATH,
    OFFER_DISCOVERY_TENURE_ID,
    OfferDiscoveryEnvironment,
    OfferDiscoveryEnvironmentDefaults,
    resolve_base_url,
    resolve_environment,
    with_environment_defaults,
)
from .types import (
    Amount,
    Offer,
    OfferDiscoveryClientConfig,
    OfferDiscoveryLogger,
    OfferDiscoveryOptions,
    OfferDiscoveryRequest,
    OfferDiscoveryResponse,
    ProductAmount,
    ProductDetail,
)
from .utils import (
    OfferDiscoveryError,
    OfferDiscoveryNetworkError,
    OfferDiscoveryValidationError,
    build_request_payload,
    parse_response,
    request_with_retry,
    validate_request,
)

__all__ = [
    "Amount",
    "DEFAULT_ENVIRONMENT",
    "OFFER_DISCOVERY_PATH",
    "OFFER_DISCOVERY_TENURE_ID",
    "Offer",
    "OfferDiscoveryClient",
    "OfferDiscoveryClientConfig",
    "OfferDiscoveryEnvironment",
    "OfferDiscoveryEnvironmentDefaults",
    "OfferDiscoveryError",
    "OfferDiscoveryLogger",
    "OfferDiscoveryNetworkError",
    "OfferDiscoveryOptions",
    "OfferDiscoveryRequest",
    "OfferDiscoveryResponse",
    "OfferDiscoveryValidationError",
    "ProductAmount",
    "ProductDetail",
    "build_request_payload",
    "parse_response",
    "request_with_retry",
    "resolve_base_url",
    "resolve_environment",
    "validate_request",
    "with_environment_defaults",
]

__version__ = "0.1.0"
