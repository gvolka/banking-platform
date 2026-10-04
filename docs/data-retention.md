# How long we keep things

What a real UK bank would do, and what this project does today. The rules on the left are a reading
of the law for a portfolio project, not legal advice.

| Data | Keep it for | Why | Built |
| --- | --- | --- | --- |
| Journal entries, postings, payments | At least 5 years after the customer leaves | Money laundering rules | Yes. Can't be deleted at all |
| Identity checks | 5 years after the customer leaves | Money laundering rules | Kept. Deleting afterwards isn't built |
| Name, birthday, address | Same as identity checks | Part of the same record | Kept, encrypted. Deleting afterwards isn't built |
| Staff audit log | At least as long as what it describes | Shows who did what | Yes. Can't be deleted at all |
| Idempotency keys | 24 hours | Only useful for retries | Yes, deleted by payments-worker |
| Events waiting for Kafka | 7 days after sending | To look into problems | Yes, deleted by the relay |
| Logs and traces | 90 days | To look into problems | In the Terraform files for Kafka and network logs |

**"Delete my data."** The right to be forgotten doesn't cover what the law says to keep. So closing an
account would delete contact details that aren't needed, and keep the rest until its time is up.
The ledger itself holds account ids and references, not names. Closing accounts isn't built yet.

**"Show me my data."** Built. *Security, Download my data* collects everything from every service.
