"""Domain errors. Every error carries a stable machine-readable ``code``."""


class DomainError(Exception):
    code = "DOMAIN_ERROR"


class ValidationError(DomainError):
    code = "INVALID"


class PermissionDenied(DomainError):
    code = "FORBIDDEN"


class NotFound(DomainError):
    code = "NOT_FOUND"


class Conflict(DomainError):
    code = "CONFLICT"


class IdempotencyKeyReused(Conflict):
    code = "IDEMPOTENCY_KEY_REUSED"
