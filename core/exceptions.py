"""Custom exception classes for consistent error handling."""


class OmniAIError(Exception):
    """Base exception for OmniAI."""
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class LLMError(OmniAIError):
    """Error from LLM calls (Gemini)."""
    def __init__(self, message: str = "LLM request failed"):
        super().__init__(message, 502)


class SQLAgentError(OmniAIError):
    """Error from SQL agent (Vanna/query execution)."""
    def __init__(self, message: str = "SQL query failed"):
        super().__init__(message, 422)


class EmailError(OmniAIError):
    """Error from email operations."""
    def __init__(self, message: str = "Email operation failed"):
        super().__init__(message, 500)


class DocumentError(OmniAIError):
    """Error from document processing."""
    def __init__(self, message: str = "Document processing failed"):
        super().__init__(message, 422)


class NotFoundError(OmniAIError):
    """Resource not found."""
    def __init__(self, resource: str = "Resource"):
        super().__init__(f"{resource} not found", 404)
