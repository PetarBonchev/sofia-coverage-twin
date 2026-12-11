"""The error format of core/api/conventions rule 6: {code, message_key, params}."""


class ApiError(Exception):
    def __init__(self, status: int, code: str, params: dict | None = None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.params = params or {}

    def body(self) -> dict:
        return error_body(self.code, self.params)


def error_body(code: str, params: dict | None = None) -> dict:
    return {"code": code, "message_key": f"error.{code}", "params": params or {}}


class ProcessError(Exception):
    """Raised by a process to fail its job with a stable code."""

    def __init__(self, code: str, params: dict | None = None):
        super().__init__(code)
        self.code = code
        self.params = params or {}
