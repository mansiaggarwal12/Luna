# LUNA Security & Privacy Architecture

This document details the security model, authentication flows, data protection invariants, and privacy mechanisms implemented across the LUNA platform.

---

## 1. Security Invariants & Principles

1. **Defense in Depth**: Security controls operate across the browser client, transport layer (HTTPS/WSS), API gateway / middleware, application business logic, and database schemas.
2. **Zero Plaintext Credentials**: Passwords are never stored in plaintext or logged. Refresh tokens are hashed using SHA-256 before persistence in PostgreSQL.
3. **Strict Resource Ownership**: Every user owns their cycle observations, predictions, and feedback. Cross-user data access is rejected with HTTP 403 Forbidden.
4. **Environment & Database Isolation**: Automated tests are prevented by an active runtime guard (`db_guard.py`) from ever accessing or modifying development (`luna_db`) or production databases.
5. **Least Privilege Container Runtime**: Docker containers execute under a dedicated non-root user (`appuser`).

---

## 2. Authentication & Session Management

LUNA implements a **dual-token session architecture** that combines stateless JWT access tokens for fast API validation with stateful, revocable refresh tokens for long-lived sessions.

```
+---------------+           +---------------+           +---------------+
|    Browser    |           |    Backend    |           |  PostgreSQL   |
+---------------+           +---------------+           +---------------+
        |                           |                           |
        |  1. POST /auth/login      |                           |
        |-------------------------->|                           |
        |                           |  2. Verify bcrypt hash    |
        |                           |  3. Generate tokens       |
        |                           |  4. Store SHA-256 hash    |
        |                           |-------------------------->|
        |  5. 200 OK                |                           |
        |     Set-Cookie:           |                           |
        |       refresh_token=...   |                           |
        |       HttpOnly; Secure    |                           |
        |     Body: { access_token }|                           |
        |<--------------------------|                           |
        |                           |                           |
        |  6. Protected API Call    |                           |
        |     Authorization: Bearer |                           |
        |-------------------------->|                           |
        |                           |  7. Validate JWT          |
        |  8. API Response          |                           |
        |<--------------------------|                           |
        |                           |                           |
        |  9. POST /auth/refresh    |                           |
        |     Cookie: refresh_token |                           |
        |-------------------------->|                           |
        |                           |  10. Hash & Lookup DB     |
        |                           |-------------------------->|
        |                           |  11. Rotate & Revoke Old  |
        |                           |-------------------------->|
        |  12. 200 OK (New Tokens)  |                           |
        |<--------------------------|                           |
        |                           |                           |
        |  13. POST /auth/logout    |                           |
        |-------------------------->|                           |
        |                           |  14. Mark Revoked in DB   |
        |                           |-------------------------->|
        |  15. Clear Cookie         |                           |
        |<--------------------------|                           |
```

### 2.1 Short-Lived Access Tokens
- **Format**: JSON Web Token (JWT) signed with HMAC-SHA256 (`HS256`).
- **Lifespan**: 30 minutes (configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`).
- **Payload**: Contains subject (`sub`: user UUID) and expiration timestamp (`exp`).
- **Client Storage**: In-memory and transient local state; sent in the `Authorization: Bearer <token>` header.

### 2.2 Stateful Hashed Refresh Tokens
- **Generation**: 48 bytes of cryptographically secure randomness generated via `secrets.token_urlsafe(48)`.
- **Database Storage**: The raw token is hashed with **SHA-256** prior to database storage in the `refresh_tokens` table. A database compromise does not leak actionable refresh tokens.
- **Delivery**: Issued via a dedicated `Set-Cookie` header:
  - `HttpOnly`: Inaccessible to JavaScript, neutralizing Cross-Site Scripting (XSS) token theft.
  - `Secure`: Transmitted solely over TLS/HTTPS in production.
  - `SameSite=Lax`: Mitigates Cross-Site Request Forgery (CSRF).
  - `Path=/api/v1/auth`: Confined strictly to authentication endpoints.
- **Rotation**: Every successful call to `POST /api/v1/auth/refresh` immediately revokes the existing refresh token and issues a new pair (Refresh Token Rotation).
- **Revocation**: Invoking `POST /api/v1/auth/logout` explicitly flags the token as `revoked = True` in PostgreSQL and deletes the client cookie.

---

## 3. Rate Limiting & Abuse Prevention

LUNA integrates `slowapi` (built on `limits`) to guard authentication routes against credential stuffing and brute-force attacks.

| Endpoint | Method | Rate Limit | Behavior on Limit Exceeded |
| :--- | :--- | :--- | :--- |
| `/api/v1/auth/login` | `POST` | `5/minute` | HTTP 429 Too Many Requests (`{"detail": "Rate limit exceeded..."}`) |
| `/api/v1/auth/register` | `POST` | `3/minute` | HTTP 429 Too Many Requests |

### Clustered / Redis Support
By default in single-node environments, the limiter operates in-memory. In horizontally scaled production deployments, setting `REDIS_URL` switches the limiter to distributed Redis storage with zero code modifications.

---

## 4. Multi-Tenant Authorization & Row Isolation

- **Endpoint Scoping**: All resource endpoints (`/api/v1/cycles/{user_id}`, `/api/v1/predictions/{user_id}`) extract the authenticated caller's identity from the validated JWT token.
- **Strict Verification**: If `caller_id != user_id`, the request is immediately rejected with `HTTP 403 Forbidden`.
- **Database Indexing**: Compound indexes on `(user_id, cycle_number)` and `(user_id, prediction_timestamp DESC)` ensure that database scans never cross user boundaries.

---

## 5. Privacy Compliance & User Data Sovereignty

LUNA provides built-in mechanisms supporting GDPR and privacy compliance standards:

### 5.1 Personal Data Export (`GET /api/v1/auth/export`)
Allows users to retrieve their complete machine-readable profile, including:
- User metadata (UUID, registration date, email)
- Complete cycle history
- Statistical predictions and intervals
- Actual outcome feedback records

### 5.2 Right to Erasure / Cascading Account Deletion (`DELETE /api/v1/auth/me`)
Permanently deletes the user account. Database foreign keys are configured with `ON DELETE CASCADE` across:
- `cycles`
- `predictions`
- `prediction_feedback`
- `refresh_tokens`

All associated historical and statistical data is completely purged upon execution.

---

## 6. Infrastructure & Deployment Security

- **CORS Configuration**: Wildcards (`*`) with credentials (`credentials: include`) are explicitly blocked by browser specifications and prevented by LUNA's configuration. Allowed origins must be explicitly enumerated in `CORS_ORIGINS`.
- **Docker Non-Root User**: The production container executes as `appuser:appuser` (UID 1000) rather than `root`.
- **Secret Validation**: At startup, `backend/app/main.py` validates that `JWT_SECRET` is not set to insecure default placeholders when running in production mode.
