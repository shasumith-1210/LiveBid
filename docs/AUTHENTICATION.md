# Authentication and Sessions

## Account lifecycle

1. A user registers as a buyer or seller.
2. The backend creates a user with `is_verified=false` and sends an email-verification link when mail delivery is configured.
3. The verification endpoint validates and consumes the verification token.
4. Login rejects accounts that are not verified or are inactive.

Password hashes are generated and checked using Flask-Bcrypt. Password reset tokens and email verification tokens are stored as SHA-256 hashes with expiry and used timestamps.

## Access and refresh credentials

- The API uses Flask-JWT-Extended access tokens.
- `JWT_ACCESS_TOKEN_EXPIRES` is configured to **15 minutes** in `backend/app/config.py`.
- Refresh tokens are random values stored as hashes in `refresh_tokens` and delivered in the `livebid_refresh` cookie.
- A separate `livebid_csrf` cookie is used with the `X-CSRF-Token` request header for refresh/logout protection.
- Refresh-token lifetime defaults to **14 days** in `auth/sessions.py`.
- Refresh requests rotate the token. Reuse outside the short configured race grace period can revoke the token family.
- Logout revokes the session family and clears the cookies. Access tokens are rejected when their associated refresh-token family has no live token.

## Cookie and origin configuration

| Variable | Purpose |
|---|---|
| `REFRESH_COOKIE_SECURE` | Controls the `Secure` flag on refresh and CSRF cookies; use `true` over HTTPS |
| `FRONTEND_ORIGINS` | Comma-separated exact browser origins allowed for CORS and Socket.IO |
| `FRONTEND_URL` | Base URL used when constructing frontend links in email flows |

The application rejects wildcard `FRONTEND_ORIGINS` because credentialed cookies are used. For local development, the sample configuration sets the cookie secure flag to false and includes local origins. Do not use that setting for a public HTTPS deployment.

## Socket.IO authentication

The browser supplies the access token in the Socket.IO connection auth payload (`auth.token`). The backend validates token type, user status, and the associated live refresh-token family. Authenticated users are placed in their user and session rooms. Joining an auction room requires an authenticated connection and a valid auction ID.

## Security practices

- Generate separate, high-entropy `SECRET_KEY` and `JWT_SECRET_KEY` values.
- Use HTTPS and secure cookies in hosted environments.
- Keep refresh cookies HttpOnly; send the CSRF value in the required header for protected cookie operations.
- Do not store credentials or tokens in source control.
- Configure exact trusted frontend origins.
- Keep database and Redis services private.
