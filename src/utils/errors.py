class AppError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def invalid(message="Dữ liệu không hợp lệ"):
    return AppError("VALIDATION", message)
