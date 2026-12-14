"""Domain exceptions shared by integrations, ingestion and the API layer."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base error carrying a machine-readable code and an HTTP status for the API layer."""

    code = "INTERNAL_ERROR"
    status_code = 500

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    code = "NOT_FOUND"
    status_code = 404


class ConfigurationError(AppError):
    """A required setting (credential, user agent, ...) is missing or invalid."""

    code = "CONFIGURATION_ERROR"
    status_code = 500


class IntegrationDisabledError(AppError):
    """The integration is intentionally disabled (e.g. YouTube compliance PENDING)."""

    code = "INTEGRATION_DISABLED"
    status_code = 503


class ExternalAPIError(AppError):
    """An external API returned an error or an unusable response."""

    code = "EXTERNAL_API_ERROR"
    status_code = 502

    def __init__(
        self,
        message: str,
        *,
        source: str,
        http_status: int | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message, details=details)
        self.source = source
        self.http_status = http_status


class ExternalNotFoundError(ExternalAPIError):
    """The external resource does not exist (HTTP 404) — distinct from transient failures."""


class ValidationFailedError(AppError):
    """External payload failed schema validation."""

    code = "VALIDATION_ERROR"
    status_code = 422


class ModelUnavailableError(AppError):
    """No servable prediction model for the requested horizon(s) (Stage 4)."""

    code = "MODEL_UNAVAILABLE"
    status_code = 503


class PredictionFailedError(AppError):
    """A loaded model failed to produce a prediction. The message stays generic."""

    code = "PREDICTION_FAILED"
    status_code = 500


class QuotaExceededError(AppError):
    """A local or provider API quota is exhausted (e.g. YouTube `quotaExceeded`)."""

    code = "QUOTA_EXCEEDED"
    status_code = 503
