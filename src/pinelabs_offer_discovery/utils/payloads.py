from __future__ import annotations

from typing import Any, Dict, List

from ..types.types import (
    Amount,
    Offer,
    OfferDiscoveryRequest,
    ProductAmount,
    ProductDetail,
)
from ..config.environments import OFFER_DISCOVERY_TENURE_ID
from .errors import OfferDiscoveryValidationError


def validate_request(request: OfferDiscoveryRequest) -> None:
    if request is None:
        raise OfferDiscoveryValidationError("OfferDiscoveryRequest is required")

    if not isinstance(request.order_amount, Amount) or not isinstance(request.order_amount.value, int):
        raise OfferDiscoveryValidationError("OfferDiscoveryRequest.order_amount.value must be an integer (paise)")
    if request.order_amount.value <= 0:
        raise OfferDiscoveryValidationError("OfferDiscoveryRequest.order_amount.value must be positive")
    if not (request.order_amount.currency or "").strip():
        raise OfferDiscoveryValidationError("OfferDiscoveryRequest.order_amount.currency is required")

    if not request.product_details:
        raise OfferDiscoveryValidationError("OfferDiscoveryRequest.product_details must contain at least one product")

    for index, product in enumerate(request.product_details):
        if not isinstance(product, ProductDetail):
            raise OfferDiscoveryValidationError(f"product_details[{index}] must be a ProductDetail")
        if not (product.product_code or "").strip():
            raise OfferDiscoveryValidationError(f"product_details[{index}].product_code is required")
        if not isinstance(product.product_amount, ProductAmount):
            raise OfferDiscoveryValidationError(
                f"product_details[{index}].product_amount must be a ProductAmount"
            )
        if not isinstance(product.product_amount.value, int) or product.product_amount.value <= 0:
            raise OfferDiscoveryValidationError(
                f"product_details[{index}].product_amount.value must be a positive integer (paise)"
            )
        if not (product.product_amount.currency or "").strip():
            raise OfferDiscoveryValidationError(
                f"product_details[{index}].product_amount.currency is required"
            )


def build_request_payload(request: OfferDiscoveryRequest) -> Dict[str, Any]:
    validate_request(request)
    payload: Dict[str, Any] = {
        "order_amount": {
            "currency": request.order_amount.currency,
            "value": int(request.order_amount.value),
        },
        "product_details": [
            {
                "product_code": product.product_code,
                "product_amount": {
                    "value": int(product.product_amount.value),
                    "currency": product.product_amount.currency,
                },
            }
            for product in request.product_details
        ],
        "tenure": {"tenure_id": OFFER_DISCOVERY_TENURE_ID},
    }
    if request.future_date:
        payload["future_date"] = request.future_date
    return payload


def parse_response(payload: Any) -> List[Offer]:
    """Pull a list of offers out of the discovery API response.

    The discovery API may return offers in several shapes:
    - `[offer, ...]` (top-level array)
    - `{"data": [offer, ...]}` (envelope)
    - `{"offers": [offer, ...]}` (named)
    - `{"data": {"offers": [offer, ...]}}` (nested)
    - `{"offer_response": {...}}` (alt)
    """
    offers_raw: List[Any] = []
    record = payload if isinstance(payload, dict) else None

    if isinstance(payload, list):
        offers_raw = payload
    elif record is not None:
        if isinstance(record.get("data"), list):
            offers_raw = record["data"]
        elif isinstance(record.get("offers"), list):
            offers_raw = record["offers"]
        elif isinstance(record.get("data"), dict):
            inner = record["data"]
            if isinstance(inner.get("offers"), list):
                offers_raw = inner["offers"]
            elif isinstance(inner.get("data"), list):
                offers_raw = inner["data"]
            elif isinstance(inner, list):
                offers_raw = inner
            else:
                offers_raw = [inner]
        elif isinstance(record.get("offer_response"), list):
            offers_raw = record["offer_response"]
        elif isinstance(record.get("offers_response"), list):
            offers_raw = record["offers_response"]
        else:
            # Unknown shape — surface the whole payload as a single offer's raw.
            offers_raw = [record]

    parsed: List[Offer] = []
    for item in offers_raw:
        if isinstance(item, Offer):
            parsed.append(item)
            continue
        if not isinstance(item, dict):
            continue
        parsed.append(_offer_from_dict(item))
    return parsed


def _amount_from_dict(value: Any) -> Amount | None:
    if value is None:
        return None
    if isinstance(value, Amount):
        return value
    if isinstance(value, dict):
        return Amount(
            value=_to_int(value.get("value")),
            currency=str(value.get("currency") or "INR"),
        )
    return None


def _to_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        try:
            return int(float(value or 0))
        except (TypeError, ValueError):
            return 0


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _offer_from_dict(item: Dict[str, Any]) -> Offer:
    monthly = item.get("monthly_installment") or item.get("monthlyInstallment") or item.get("emi_amount")
    down = item.get("down_payment") or item.get("downPayment") or item.get("downpayment")
    total = item.get("total_amount") or item.get("totalAmount") or item.get("total_payable_amount")
    tenure_value = item.get("tenure_id") or item.get("tenureId") or item.get("tenure")
    tenure_months = item.get("tenure_months") or item.get("tenureMonths") or item.get("months")
    interest = item.get("interest_rate") or item.get("interestRate") or item.get("rate_of_interest")
    return Offer(
        offer_id=item.get("offer_id") or item.get("offerId") or item.get("id"),
        offer_type=item.get("offer_type") or item.get("offerType") or item.get("type"),
        tenure_id=str(tenure_value) if tenure_value is not None else None,
        tenure_months=_to_int(tenure_months) if tenure_months is not None else None,
        interest_rate=_to_float(interest),
        monthly_installment=_amount_from_dict(monthly),
        down_payment=_amount_from_dict(down),
        total_amount=_amount_from_dict(total),
        product_code=item.get("product_code") or item.get("productCode"),
        bank_name=item.get("bank_name") or item.get("bankName") or item.get("bank"),
        issuer_name=item.get("issuer_name") or item.get("issuerName") or item.get("issuer"),
        raw=item,
    )
