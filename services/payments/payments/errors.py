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


class AccountNotFound(DomainError):
    status_code = 404
    default_code = "account_not_found"
    default_detail = "No such account."


class CurrencyMismatch(DomainError):
    status_code = 422
    default_code = "currency_mismatch"
    default_detail = "Both accounts must be in the same currency. Exchange the money first."


class SameAccount(DomainError):
    status_code = 422
    default_code = "same_account"
    default_detail = "Choose a different account to send to."


class PaymentFailed(DomainError):
    status_code = 409
    default_code = "payment_failed"
    default_detail = "The payment didn't go through, and no money has moved."


class KeyMissing(DomainError):
    status_code = 400
    default_code = "idempotency_key_missing"
    default_detail = "Send a new UUID in the Idempotency-Key header with each payment."


class KeyReused(DomainError):
    status_code = 422
    default_code = "idempotency_key_reused"
    default_detail = "This Idempotency-Key was already used for a different request."


class StillWorking(DomainError):
    status_code = 409
    default_code = "still_working"
    default_detail = "This payment is being processed right now. Try again in a few seconds."


class NotInReview(DomainError):
    status_code = 409
    default_code = "not_in_review"
    default_detail = "This payment isn't waiting for a review."


class StepUpNeeded(DomainError):
    status_code = 403
    default_code = "step_up_needed"
    default_detail = "Enter a code from your authenticator app to send this much."


class NotPosted(DomainError):
    status_code = 409
    default_code = "not_posted"
    default_detail = "Only a payment that went through can be reversed."


class BadSignature(DomainError):
    status_code = 400
    default_code = "bad_signature"
    default_detail = "This webhook wasn't signed by the card provider."


class QuoteExpired(DomainError):
    status_code = 409
    default_code = "quote_expired"
    default_detail = "This rate has expired. Get a new one."


class QuoteUsed(DomainError):
    status_code = 409
    default_code = "quote_used"
    default_detail = "This rate was already used."


class TooSmallToExchange(DomainError):
    status_code = 422
    default_code = "too_small"
    default_detail = "That is too little to exchange."


class SameCurrency(DomainError):
    status_code = 422
    default_code = "same_currency"
    default_detail = "Choose two accounts in different currencies."
