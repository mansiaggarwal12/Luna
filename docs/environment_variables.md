# LUNA Environment Variables Reference

This document provides a comprehensive specification of all environment variables supported by the LUNA platform across backend services and frontend applications.

---

## 1. Backend Environment Variables

| Variable | Type | Default Value | Description |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | string | `development` | Operating mode: `development`, `testing`, or `production`. Aliased to `APP_ENV`. |
| `PROJECT_NAME` | string | `LUNA Menstrual Cycle Prediction Backend` | Display title for OpenAPI and Swagger documentation. |
| `DATABASE_URL` | string | `postgresql+psycopg://postgres@127.0.0.1:5432/luna_db` | Primary relational database connection URL. Automatically normalizes `postgres://` or `postgresql://` to `postgresql+psycopg://`. |
| `TEST_DATABASE_URL` | string | `postgresql+psycopg://postgres@127.0.0.1:5432/luna_test` | Isolated test database URL. Must strictly target a database named `luna_test`. |
| `JWT_SECRET` | string | *Dev placeholder* | Secret key for signing JWT access tokens (minimum 32 characters in production). Aliased to `JWT_SECRET_KEY`. |
| `JWT_ALGORITHM` | string | `HS256` | Cryptographic algorithm used to sign JWT tokens. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | integer | `30` | Lifespan of short-lived JWT access tokens in minutes. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | integer | `7` | Lifespan of refresh token sessions in days. |
| `COOKIE_SECURE` | boolean | `false` (dev) / `true` (prod) | Whether refresh token cookies require HTTPS. Set to `true` in production. |
| `COOKIE_SAMESITE` | string | `lax` | SameSite cookie policy: `lax`, `strict`, or `none`. |
| `CORS_ORIGINS` | string | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated list of allowed frontend origins for CORS. Aliased to `LUNA_ALLOWED_ORIGINS`. |
| `REDIS_URL` | string | `None` (in-memory) | Optional Redis URL (e.g. `redis://localhost:6379/0`) for distributed rate limiting across multiple backend instances. |
| `RATE_LIMIT_LOGIN` | string | `5/minute` | Rate limit window for `POST /api/v1/auth/login`. |
| `RATE_LIMIT_REGISTER` | string | `3/minute` | Rate limit window for `POST /api/v1/auth/register`. |
| `DB_POOL_SIZE` | integer | `5` | SQLAlchemy connection pool size. |
| `DB_MAX_OVERFLOW` | integer | `10` | Maximum temporary connections exceeding pool size. |
| `DB_POOL_RECYCLE` | integer | `1800` | Connection recycling interval in seconds (30 minutes). |

---

## 2. Frontend Environment Variables

| Variable | Type | Default Value | Description |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | string | `http://127.0.0.1:8000` | The public base URL of the FastAPI backend service (e.g. `https://luna-api.onrender.com`). |

---

## 3. Production Environment Checklist

When configuring production deployment environments (e.g., Render, Railway, or VPS), ensure the following:

1. **`JWT_SECRET`**: Generated using a secure random generator:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. **`ENVIRONMENT`**: Set strictly to `production`.
3. **`COOKIE_SECURE`**: Set strictly to `true`.
4. **`CORS_ORIGINS`**: Explicitly set to the frontend production URL (e.g. `https://luna-app.onrender.com`), with no trailing slash.
5. **`DATABASE_URL`**: Provided by your cloud managed PostgreSQL service.
