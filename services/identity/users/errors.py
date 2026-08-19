from ledgerly_common.errors import DomainError


class LoginFailed(DomainError):
    # The same answer for a wrong password and an unknown email, so it gives nothing away.
    status_code = 401
    default_code = "login_failed"
    default_detail = "The email or password is wrong."


class WrongCode(DomainError):
    status_code = 401
    default_code = "wrong_code"
    default_detail = "That code isn't right, or it has already been used."


class MfaAlreadyOn(DomainError):
    status_code = 409
    default_code = "mfa_already_on"
    default_detail = "Two-step login is already on."


class ResetLinkExpired(DomainError):
    status_code = 400
    default_code = "reset_link_expired"
    default_detail = "This link has expired or was already used."


class SessionExpired(DomainError):
    status_code = 401
    default_code = "session_expired"
    default_detail = "Please log in again."
