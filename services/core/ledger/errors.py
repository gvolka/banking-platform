from ledgerly_common.errors import DomainError


class AccountNotFound(DomainError):
    status_code = 404
    default_code = "account_not_found"
    default_detail = "No such account."


class AccountNotActive(DomainError):
    status_code = 409
    default_code = "account_not_active"
    default_detail = "This account can't be used for that."


class InvalidJournal(DomainError):
    status_code = 422
    default_code = "invalid_journal"
    default_detail = "The postings are not a valid journal entry."


class IdempotencyConflict(DomainError):
    status_code = 409
    default_code = "idempotency_conflict"
    default_detail = "This key was already used for a different request."


class AlreadyReversed(DomainError):
    status_code = 409
    default_code = "already_reversed"
    default_detail = "This entry has already been reversed."


class InsufficientFunds(DomainError):
    status_code = 409
    default_code = "insufficient_funds"
    default_detail = "There isn't enough money in this account."


class TooManyAccounts(DomainError):
    status_code = 409
    default_code = "too_many_accounts"
    default_detail = "You already have as many accounts as we allow."


class HoldNotActive(DomainError):
    status_code = 409
    default_code = "hold_not_active"
    default_detail = "This hold has already been used, released or has expired."
