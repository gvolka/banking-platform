from ledgerly_common.errors import DomainError


class LoginFailed(DomainError):
    # The same answer for a wrong password and an unknown email, so it gives nothing away.
    status_code = 401
    default_code = "login_failed"
    default_detail = "The email or password is wrong."


class SessionExpired(DomainError):
    status_code = 401
    default_code = "session_expired"
    default_detail = "Please log in again."
