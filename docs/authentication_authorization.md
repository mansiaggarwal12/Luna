# LUNA Authentication & Authorization Architecture (Backend Phase 4)

## 1. Overview & Objectives

LUNA Backend Phase 4 establishes a production-oriented authentication and authorization boundary for the FastAPI backend, securing cycle logging and prediction persistence while preserving complete separation from the frozen ML inference engine.

```
HTTP Client
    │
    ▼
FastAPI Routing (backend.app.api.routes.auth, cycles, predictions)
    │
    ▼
Authentication Dependency (backend.app.api.deps.get_current_user)
    │  • Extracts Authorization: Bearer <token>
    │  • Validates HS256 JWT signature & expiration
    │  • Resolves authenticated User entity from PostgreSQL
    │
    ▼
Authorization & Ownership Boundary
    │  • Validates current_user.id ownership
    │  • Rejects cross-user data access with HTTP 403 Forbidden
    │
    ▼
Database / Domain Service Layer
    │
    ▼
Frozen ML Inference Engine (ml.inference.generate_prediction)
    │  • Untouched, zero authentication logic
    │
    ▼
JSON Response
```

---

## 2. Authentication Flows

### 2.1 User Registration (`POST /api/v1/auth/register`)
1. **Input Validation**: Accepts `email` (normalized to lowercase stripped format) and `password` (minimum 8 characters).
2. **Duplicate Prevention**: Queries `User.email == email`. Rejects existing accounts with `HTTP 409 Conflict`.
3. **Cryptographic Hashing**: Computes a salted hash using `bcrypt.hashpw` with an automatically generated per-user salt.
4. **Persistence**: Saves `User(email=email, password_hash=pw_hash)`.
5. **Response**: Returns `UserResponse(id, email, created_at)` with `HTTP 201 Created`. Plaintext passwords and `password_hash` are **never** returned.

### 2.2 User Login (`POST /api/v1/auth/login`)
1. **Credential Validation**: Accepts `email` and `password`.
2. **Constant-Time Verification**: Compares plaintext password against stored bcrypt hash using `bcrypt.checkpw`.
3. **Generic Error Response**: Returns `HTTP 401 Unauthorized` with `detail: "Incorrect email or password."` and `WWW-Authenticate: Bearer` header on any mismatch (non-existent email or wrong password), preventing account enumeration attacks.
4. **Token Generation**: Generates a signed HS256 JWT access token.
5. **Response**: Returns `TokenResponse(access_token, token_type="bearer")` with `HTTP 200 OK`.

### 2.3 Current User Identity (`GET /api/v1/auth/me`)
Returns public profile data for the authenticated token holder (`id`, `email`, `created_at`). Requires `get_current_user`.

---

## 3. Cryptographic Security & JWT Structure

### 3.1 Password Storage
* **Algorithm**: `bcrypt` with adaptive salt generation.
* **Storage Column**: `users.password_hash` (`VARCHAR(255)`).
* **Guarantees**:
  - Plaintext passwords are never persisted to disk or logged.
  - Reversible encryption is strictly prohibited.
  - Passwords are never placed into JWT payloads or prediction metadata.

### 3.2 Access Token Specifications
* **Signature Algorithm**: HMAC-SHA256 (`HS256`).
* **Secret Management**: Loaded via `settings.JWT_SECRET_KEY` from the environment. Hardcoded production credentials are prohibited.
* **Payload Claims**:
  - `sub`: Authenticated user UUID string (`str(user.id)`).
  - `iat`: Timestamp of token issuance (UTC).
  - `exp`: Expiration timestamp (`iat + ACCESS_TOKEN_EXPIRE_MINUTES`).

---

## 4. Authorization & Ownership Enforcement

### 4.1 The Authenticated User Dependency (`get_current_user`)
All protected endpoints resolve identity via `get_current_user`:
* **Missing Token**: Returns `HTTP 401 Unauthorized`.
* **Malformed / Bad Signature**: Returns `HTTP 401 Unauthorized`.
* **Expired Token**: Returns `HTTP 401 Unauthorized` (`"Authentication token has expired."`).
* **Invalid Subject / Deleted User**: Returns `HTTP 401 Unauthorized`.

### 4.2 Cross-User Data Isolation
Client-provided `user_id` values in request payloads or path parameters are **never trusted as proof of authorization**:

1. **Cycle Observations (`POST /api/v1/cycles`, `GET /api/v1/cycles/{user_id}`)**:
   - If payload `user_id != current_user.id`: Returns `HTTP 403 Forbidden` (`"Access denied: cannot create cycles for another user."`).
   - If path `user_id != current_user.id`: Returns `HTTP 403 Forbidden` (`"Access denied: cannot access another user's cycles."`).
2. **Prediction Generation (`POST /api/v1/predictions`)**:
   - If payload `user_id != current_user.id`: Returns `HTTP 403 Forbidden` (`"Access denied: cannot generate predictions for another user."`).
   - Forces persistence ownership to `current_user.id`.
   - Unauthenticated requests can only execute stateless in-memory predictions where explicit `cycles: [...]` are provided without database access.
3. **Prediction Retrieval (`GET /api/v1/predictions/{user_id}`, `GET /api/v1/predictions/{user_id}/{prediction_id}`)**:
   - If path `user_id != current_user.id`: Returns `HTTP 403 Forbidden`.
   - Single prediction lookup enforces query scoping: `WHERE id = :prediction_id AND user_id = :current_user_id`. Returns `HTTP 404` if the prediction does not belong to that user.

---

## 5. Endpoints Summary

| Endpoint | Method | Auth Required | Status Codes | Description |
| :--- | :---: | :---: | :---: | :--- |
| `/health` | `GET` | No | `200` | Liveness health check |
| `/api/v1/auth/register` | `POST` | No | `201, 409, 422` | Account registration |
| `/api/v1/auth/login` | `POST` | No | `200, 401, 422` | Credential login & token issue |
| `/api/v1/auth/me` | `GET` | Yes | `200, 401` | Authenticated user profile |
| `/api/v1/cycles` | `POST` | Yes | `201, 401, 403, 409, 422` | Log completed cycle |
| `/api/v1/cycles/{user_id}` | `GET` | Yes | `200, 401, 403, 404` | List user completed cycles |
| `/api/v1/predictions` | `POST` | Optional* | `200, 401, 403, 422` | Generate & persist prediction |
| `/api/v1/predictions/{user_id}` | `GET` | Yes | `200, 401, 403, 404` | List user predictions |
| `/api/v1/predictions/{user_id}/{prediction_id}` | `GET` | Yes | `200, 401, 403, 404` | Retrieve single prediction |

*\*`POST /api/v1/predictions` requires authentication when requesting user-persisted predictions (`user_id` passed or Bearer token passed). Stateless in-memory predictions (`cycles: [...]`) remain public for compatibility.*

---

## 6. Environment Configuration

```bash
# JWT Authentication Configuration
JWT_SECRET_KEY=replace-with-a-secure-random-secret-key-minimum-32-chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

---

## 7. Security Limitations & Future Work

The Phase 4 security implementation enforces authenticated identity and horizontal authorization isolation. The following items are deliberately deferred to future production milestones:
* **No Refresh Tokens**: Token renewal via refresh tokens is not yet implemented. Access tokens expire after 30 minutes.
* **No Email Verification**: Email accounts are registered without proof-of-ownership challenge emails.
* **No Password Reset**: Self-service forgotten-password workflows are out of scope.
* **No Administrative Roles**: Role-based access control (RBAC) is not implemented; all accounts operate under standard user permissions.
* **No Multi-Factor Authentication (MFA)**: Single-factor password credentials only.
