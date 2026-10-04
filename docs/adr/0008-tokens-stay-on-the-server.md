# 8. The browser never sees a token

**Decided.** The Next.js server logs in for the browser and keeps the tokens in `HttpOnly`,
`SameSite=Strict` cookies. Pages call `/bff/...`, and the server adds the token on the way through.

**Why.** Anything in `localStorage` can be read by any script on the page, so one bad dependency is
enough to take over accounts. A cookie that scripts can't read still gets sent, so there are two
more checks: `SameSite`, and the `Origin` of every request that changes something.

**Tokens.** Access tokens last 15 minutes and are signed with RS256, so services check them with a
public key and only Identity can make one. Refresh tokens work once. Using one twice means somebody
copied it, and logs the customer out everywhere.

**The price.** A page sends several requests together, and they'd all refresh at once and look like
a thief. So the web server lets them share one refresh, and the gateway sends each session to the
same copy of the web server.
