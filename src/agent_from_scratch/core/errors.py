"""Errors the API turns into clear messages."""


class AppError(Exception):
    status_code = 500


class LLMUnavailableError(AppError):
    """The LLM provider is unreachable or rejected our request."""

    status_code = 503


class AgentStoppedError(AppError):
    """The agent did not finish within its limits."""

    status_code = 502


class NotAllowedError(AppError):
    """The action is only available from this computer."""

    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class RejectedError(Exception):
    """The model asked for something wrong. The message goes back to the model, so it can fix it."""
