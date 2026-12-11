class CerlumeError(Exception):
    status_code: int = 500
    code: str = "internal_error"


class NotFound(CerlumeError):
    status_code = 404
    code = "not_found"


class Unauthorized(CerlumeError):
    status_code = 401
    code = "unauthorized"


class Forbidden(CerlumeError):
    status_code = 403
    code = "forbidden"


class RateLimited(CerlumeError):
    status_code = 429
    code = "rate_limited"


class DemoLimitReached(CerlumeError):
    status_code = 429
    code = "demo_limit_reached"


class BudgetExceeded(CerlumeError):
    status_code = 503
    code = "budget_exceeded"


class UploadTooLarge(CerlumeError):
    status_code = 413
    code = "upload_too_large"


class UnsupportedImage(CerlumeError):
    status_code = 415
    code = "unsupported_image"


class NotAProduct(CerlumeError):
    status_code = 422
    code = "not_a_product"


class DuplicateImage(CerlumeError):
    status_code = 409
    code = "duplicate_image"


class LlmTimeout(CerlumeError):
    status_code = 504
    code = "llm_timeout"


class LlmOutputInvalid(CerlumeError):
    status_code = 502
    code = "llm_output_invalid"


class LlmUnavailable(CerlumeError):
    status_code = 502
    code = "llm_unavailable"


class InvalidKey(CerlumeError):
    status_code = 400
    code = "invalid_key"


class DuplicateSource(CerlumeError):
    status_code = 409
    code = "duplicate_source"


class InvalidProductData(CerlumeError):
    status_code = 422
    code = "invalid_product_data"
