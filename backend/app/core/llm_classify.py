import openai

from app.core.errors import CerlumeError, LlmTimeout, LlmUnavailable

RATE_LIMITED_STATUS = 429
SERVER_ERROR_STATUS = 500


def classify(error: openai.APIError) -> tuple[CerlumeError, bool]:
    if isinstance(error, openai.APITimeoutError):
        return LlmTimeout(str(error)), True
    if isinstance(error, openai.APIStatusError):
        status = error.status_code
        retryable = status == RATE_LIMITED_STATUS or status >= SERVER_ERROR_STATUS
        return LlmUnavailable(f"{status}: {error.message}"), retryable
    return LlmUnavailable(str(error)), isinstance(error, openai.APIConnectionError)
