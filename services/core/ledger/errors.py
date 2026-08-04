from ledgerly_common.errors import DomainError


class AccountNotFound(DomainError):
    status_code = 404
    default_code = "account_not_found"
    default_detail = "No such account."


class AccountNotActive(DomainError):
    status_code = 409
    default_code = "account_not_active"
    default_detail = "This account can't be used for that."
