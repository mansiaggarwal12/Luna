"""
LUNA Backend Service Exceptions
===============================
Domain-specific exceptions raised by backend services and mapped to HTTP status codes.
"""


class UserNotFoundError(Exception):
    """Raised when a referenced user does not exist in the database."""
    def __init__(self, message: str = "User not found."):
        super().__init__(message)


class PredictionNotFoundError(Exception):
    """Raised when a requested prediction is not found."""
    def __init__(self, message: str = "Prediction not found."):
        super().__init__(message)


class DuplicateCycleError(Exception):
    """Raised when a cycle observation with the same cycle_number already exists for a user."""
    def __init__(self, message: str = "Cycle number already exists for user."):
        super().__init__(message)


class CycleNotFoundError(Exception):
    """Raised when a requested cycle observation is not found."""
    def __init__(self, message: str = "Cycle observation not found."):
        super().__init__(message)


class DuplicateFeedbackError(Exception):
    """Raised when feedback has already been submitted for a prediction."""
    def __init__(self, message: str = "Feedback has already been recorded for this prediction."):
        super().__init__(message)


class FeedbackNotFoundError(Exception):
    """Raised when feedback for a prediction is not found."""
    def __init__(self, message: str = "Feedback not found for this prediction."):
        super().__init__(message)


class OwnershipError(Exception):
    """Raised when an authenticated user attempts to access or modify a resource owned by another user."""
    def __init__(self, message: str = "Access denied: resource belongs to another user."):
        super().__init__(message)


class PeriodNotFoundError(Exception):
    """Raised when a requested period log entry is not found."""
    def __init__(self, message: str = "Period log entry not found."):
        super().__init__(message)


class PeriodOverlapError(Exception):
    """Raised when a period date range overlaps or conflicts with an existing period log."""
    def __init__(self, message: str = "Selected dates overlap with an existing recorded period."):
        super().__init__(message)
