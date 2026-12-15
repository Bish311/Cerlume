class CerlumeError(Exception):
    status_code: int = 500
    code: str = "internal_error"
    fixed_message: str | None = None

    def client_message(self) -> str:
        return self.fixed_message or str(self)


class NotFound(CerlumeError):
    status_code = 404
    code = "not_found"


class Unauthorized(CerlumeError):
    status_code = 401
    code = "unauthorized"


class Forbidden(CerlumeError):
    status_code = 403
    code = "forbidden"


class Waitlisted(Forbidden):
    code = "waitlisted"


class RateLimited(CerlumeError):
    status_code = 429
    code = "rate_limited"


class SignInRequired(CerlumeError):
    status_code = 401
    code = "sign_in_required"


class QuotaExhausted(CerlumeError):
    status_code = 429
    code = "daily_quota"


class WaitlistedQuotaExhausted(QuotaExhausted):
    code = "waitlisted_quota"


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


class UnsafeImage(CerlumeError):
    status_code = 422
    code = "unsafe_image"


class EnrichUnavailable(CerlumeError):
    status_code = 503
    code = "enrich_unavailable"


class DuplicateImage(CerlumeError):
    status_code = 409
    code = "duplicate_image"


class LlmTimeout(CerlumeError):
    status_code = 504
    code = "llm_timeout"
    fixed_message = "the language model took too long"


class DatabaseTimeout(CerlumeError):
    status_code = 504
    code = "db_timeout"
    fixed_message = "the database took too long"


class LlmOutputInvalid(CerlumeError):
    status_code = 502
    code = "llm_output_invalid"
    fixed_message = "the language model returned unusable output"


class LlmUnavailable(CerlumeError):
    status_code = 502
    code = "llm_unavailable"
    fixed_message = "the language model is unavailable"


class InvalidKey(CerlumeError):
    status_code = 400
    code = "invalid_key"


class DuplicateSource(CerlumeError):
    status_code = 409
    code = "duplicate_source"


class InvalidProductData(CerlumeError):
    status_code = 422
    code = "invalid_product_data"


class StorageFailure(CerlumeError):
    status_code = 502
    code = "storage_failure"


class InvalidSearchLimit(CerlumeError):
    code = "invalid_search_limit"


class InvalidSearchRequest(CerlumeError):
    status_code = 422
    code = "invalid_search_request"


class InvalidMetricInput(CerlumeError):
    status_code = 422
    code = "invalid_metric_input"


class EvalFailure(CerlumeError):
    status_code = 500
    code = "eval_failure"


class CacheFlushFailure(CerlumeError):
    status_code = 503
    code = "cache_flush_failure"


class SupabaseAdminFailure(CerlumeError):
    status_code = 502
    code = "supabase_admin_failure"
    fixed_message = "the auth provider rejected the request"
