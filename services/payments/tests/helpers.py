import uuid

ALICE = uuid.uuid4()


def make_payment(**fields):
    from payments.services import states

    defaults = {
        "customer_id": uuid.uuid4(),
        "source_account_id": uuid.uuid4(),
        "destination_account_id": uuid.uuid4(),
        "amount_minor": 1_000,
        "currency": "GBP",
    }
    return states.create(**defaults | fields)
