from ledgerly_common.errors import DomainError


class PayeeNotFound(DomainError):
    status_code = 404
    default_code = "payee_not_found"
    default_detail = "There is no account with these details."


class NameMismatch(DomainError):
    status_code = 409
    default_code = "name_mismatch"
    default_detail = "The name doesn't match the account. Check it with the person first."


class PayeeExists(DomainError):
    status_code = 409
    default_code = "payee_exists"
    default_detail = "You have already saved this payee."


class TryAgainLater(DomainError):
    status_code = 503
    default_code = "try_again_later"
    default_detail = "We can't do this right now. Please try again in a moment."
