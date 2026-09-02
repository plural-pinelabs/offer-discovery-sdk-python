from __future__ import annotations

from typing import Any, Dict, Optional


class OfferDiscoveryError(Exception):
    """Error type raised for non-2xx offer discovery API responses."""

    def __init__(
        self,
        code: str,
        message: str,
        http_status: int,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.details = details

    @classmethod
    def from_response(cls, status: int, body: Dict[str, Any]) -> "OfferDiscoveryError":
        raw_error = body.get("error")
        if isinstance(raw_error, str):
            return cls(
                body.get("code", "OFFER_DISCOVERY_ERROR"),
                raw_error,
                status,
                body.get("additional_error_details"),
            )
        err = raw_error if isinstance(raw_error, dict) else body
        return cls(
            err.get("code", "OFFER_DISCOVERY_INTERNAL_ERROR"),
            err.get("message", f"HTTP {status}"),
            status,
            err.get("additional_error_details"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": str(self),
                "additional_error_details": self.details,
            }
        }


class OfferDiscoveryNetworkError(Exception):
    """Network error raised when the offer discovery API cannot be reached."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        self.cause = cause


class OfferDiscoveryValidationError(Exception):
    """Raised when request inputs fail client-side validation."""
