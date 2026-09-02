"""Pine Labs Online Offer Discovery environment base URLs."""
from __future__ import annotations

from enum import Enum


class OfferDiscoveryEnvironment(str, Enum):
    """Pine Labs Online Offer Discovery environments.

    - `UAT`: User-acceptance testing endpoint (`pluraluat.v2.pinepg.in`).
    - `PROD`: Production endpoint (`api.pluralpay.in`).
    """

    UAT = "UAT"
    PROD = "PROD"


OFFER_DISCOVERY_ENVIRONMENT_BASE_URLS = {
    OfferDiscoveryEnvironment.UAT: "https://pluraluat.v2.pinepg.in",
    OfferDiscoveryEnvironment.PROD: "https://api.pluralpay.in",
}


OfferDiscoveryEnvironmentDefaults = {
    OfferDiscoveryEnvironment.UAT: {
        "requestTimeoutMs": 60_000,
        "maxRetries": 3,
        "initialRetryDelayMs": 500,
    },
    OfferDiscoveryEnvironment.PROD: {
        "requestTimeoutMs": 45_000,
        "maxRetries": 3,
        "initialRetryDelayMs": 500,
    },
}


DEFAULT_ENVIRONMENT: OfferDiscoveryEnvironment = OfferDiscoveryEnvironment.PROD
OFFER_DISCOVERY_PATH: str = "/api/affordability/v2/offer/discovery"
OFFER_DISCOVERY_TENURE_ID: str = "7"


def resolve_environment(env: str | OfferDiscoveryEnvironment | None = None) -> OfferDiscoveryEnvironment:
    if env is None:
        return DEFAULT_ENVIRONMENT
    if isinstance(env, OfferDiscoveryEnvironment):
        return env
    normalized = str(env).strip().upper()
    for member in OfferDiscoveryEnvironment:
        if member.value == normalized:
            return member
    raise ValueError(
        "env must be OfferDiscoveryEnvironment.UAT or OfferDiscoveryEnvironment.PROD"
    )


def resolve_base_url(env: str | OfferDiscoveryEnvironment | None = None) -> str:
    resolved = resolve_environment(env)
    return OFFER_DISCOVERY_ENVIRONMENT_BASE_URLS[resolved]


def with_environment_defaults(config) -> "OfferDiscoveryClientConfig":
    env = resolve_environment(getattr(config, "env", None))
    defaults = OfferDiscoveryEnvironmentDefaults[env]
    config.env = env
    config.requestTimeoutMs = (
        config.requestTimeoutMs if config.requestTimeoutMs is not None else defaults["requestTimeoutMs"]
    )
    config.maxRetries = defaults["maxRetries"] if config.maxRetries is None else config.maxRetries
    config.initialRetryDelayMs = (
        config.initialRetryDelayMs
        if config.initialRetryDelayMs is not None
        else defaults["initialRetryDelayMs"]
    )
    return config
