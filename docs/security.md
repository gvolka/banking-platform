# Security checklist

A self-check against the topics in [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)
level 2. Nobody independent has tested this, and it isn't a certificate.

| Topic | What's there | What's missing |
| --- | --- | --- |
| Passwords | Argon2. At least 12 characters, common ones refused. Reset links work once, for an hour | No check against leaked password lists |
| Login | Limits per address and per email. Same answer whether an account exists or not | Sign-up does say when an email is taken. Emails aren't confirmed |
| Two-step login | Authenticator app and one-time backup codes. Always needed for staff, and for payments of £500 or more | The app's secret isn't encrypted in the database. No passkeys |
| Sessions | 15-minute access tokens. Refresh tokens work once, and reuse ends every session | An access token still works for up to 15 minutes after logging out |
| Access | Checked in every service, not only at the gateway. Someone else's account is "not found" | |
| Between services | Signed tokens that last a minute, on paths the gateway hides | No mutual TLS |
| Input | Every field is checked, amounts are limited, no SQL built from text | |
| Browser | Tokens out of reach of scripts. Strict content security policy with a nonce. Origin checked | |
| Personal details | Name, birthday, address and email in Notifications are encrypted in the database | The login email in Identity isn't, because login looks it up |
| Cards | Never seen. Stripe's test mode, or a stand-in for it. Webhook signatures checked | |
| Logs | JSON, with secrets and personal details masked. Traces hold SQL without its values | |
| Staff actions | A reason is required. The audit log can't be edited or deleted, by a database trigger | No second person needed for a large reversal |
| Secrets | None in git, which CI checks in every commit. Throwaway values for a laptop | |
| Dependencies | Dependabot, Trivy on libraries and images, CodeQL | |
| Containers | Not root, no package managers inside. Read-only on Kubernetes, with closed network rules | |
