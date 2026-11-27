class ServiceError(Exception):
    """Safe user-facing failure; never include provider bodies or credentials."""

    def __init__(self, message: str, *, code: str = "service_error", retryable: bool = True):
        super().__init__(message)
        self.code = code
        self.retryable = retryable
