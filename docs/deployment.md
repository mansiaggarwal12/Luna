# LUNA Production Deployment Guide

This guide details the procedures for deploying the LUNA Menstrual Cycle Prediction platform to cloud infrastructure (such as **Render**, **Railway**, or **VPS / Docker Compose**) with production security, persistence, and automated continuous integration.

---

## 1. Production Architecture Overview

```
                          ┌─────────────────────────────┐
                          │         Web Browser         │
                          │   (React 18 + Vite SPA)     │
                          └──────────────┬──────────────┘
                                         │
                   HTTPS API Requests    │   HttpOnly Cookie
                   Authorization: Bearer │   (refresh_token)
                                         ▼
                          ┌─────────────────────────────┐
                          │       FastAPI Backend       │
                          │   (Uvicorn + slowapi Rate)  │
                          └──────────────┬──────────────┘
                                         │
                                         ▼
                          ┌─────────────────────────────┐
                          │   PostgreSQL 16 Database    │
                          │   (Users, Cycles, Preds,    │
                          │    Hashed Refresh Tokens)   │
                          └─────────────────────────────┘
```

- **Frontend**: Vite-built React Single Page Application served from a static CDN/edge (Render Static Site or Nginx).
- **Backend**: Containerized FastAPI service running Uvicorn with 2 workers, strict CORS validation, slowapi rate limiting, and lazy database engine pooling.
- **Database**: Managed PostgreSQL 16 instance with automated SSL encryption and persistent storage.
- **Session Security**: Dual-token architecture with 30-minute JWT access tokens in memory and 7-day cryptographically random refresh tokens stored in HttpOnly, SameSite cookies and hashed with SHA-256 in PostgreSQL.

---

## 2. One-Click Blueprint Deployment (Render)

LUNA includes a pre-configured `render.yaml` infrastructure-as-code specification.

### Prerequisites
1. A [Render account](https://render.com).
2. The LUNA repository pushed to your GitHub account.

### Steps
1. Navigate to the **Render Dashboard**.
2. Click **New +** and select **Blueprint**.
3. Connect your GitHub repository containing LUNA.
4. Render will automatically parse `render.yaml` and discover three services:
   - `luna-db`: Managed PostgreSQL database.
   - `luna-backend`: Docker web service running the FastAPI application and ML inference engine.
   - `luna-frontend`: Static site hosting the React single-page application.
5. In the Blueprint configuration:
   - For `luna-backend`: Set `CORS_ORIGINS` to your frontend URL (e.g. `https://luna-frontend.onrender.com`).
   - For `luna-frontend`: Set `VITE_API_BASE_URL` to your backend URL (e.g. `https://luna-backend.onrender.com`).
6. Click **Apply**.
7. Render will provision the database, build the backend Docker container, build the frontend SPA, and deploy both services over HTTPS with automatic SSL certificates.

---

## 3. Database Migrations in Production

When deploying to a fresh PostgreSQL instance, run Alembic migrations to apply the relational schema:

### Method A: Via Render One-off Shell or Job
In the Render Web Service dashboard for `luna-backend`:
1. Open the **Shell** tab.
2. Run:
   ```bash
   alembic upgrade head
   ```

### Method B: Pre-deploy Command
You can also set the **Pre-Deploy Command** in Render Web Service settings:
```bash
alembic upgrade head
```
This automatically applies any pending database migrations before the new version starts handling traffic.

---

## 4. Manual Cloud Deployment (Step-by-Step)

If deploying manually without the Blueprint:

### Step 1: Provision Managed PostgreSQL
1. Create a PostgreSQL 16 database.
2. Note the Internal and External database connection URLs.

### Step 2: Deploy Backend Web Service
1. Create a new **Web Service** from your Git repository.
2. Select **Docker** as the runtime.
3. Configure Environment Variables:
   | Variable | Value |
   | :--- | :--- |
   | `DATABASE_URL` | *Your PostgreSQL Connection URL* |
   | `JWT_SECRET` | *32+ character random string* |
   | `ENVIRONMENT` | `production` |
   | `COOKIE_SECURE` | `true` |
   | `COOKIE_SAMESITE` | `lax` |
   | `REFRESH_TOKEN_EXPIRE_DAYS` | `7` |
   | `RATE_LIMIT_LOGIN` | `5/minute` |
   | `RATE_LIMIT_REGISTER` | `3/minute` |
   | `CORS_ORIGINS` | `https://your-frontend-url.onrender.com` |
4. Set Health Check Path: `/health`.

### Step 3: Deploy Frontend Static Site
1. Create a new **Static Site** from your Git repository.
2. Set **Root Directory**: `frontend`.
3. Set **Build Command**: `npm install && npm run build`.
4. Set **Publish Directory**: `dist`.
5. Set Environment Variable:
   - `VITE_API_BASE_URL`: `https://your-backend-url.onrender.com`
6. Add Rewrite Rule:
   - Type: `Rewrite`
   - Source: `/*`
   - Destination: `/index.html`

---

## 5. Self-Hosted VPS Deployment (Docker Compose)

For deployment to an Ubuntu/Debian Virtual Private Server (DigitalOcean, AWS EC2, Linode, Hetzner):

1. Clone the repository on your server:
   ```bash
   git clone https://github.com/your-username/luna.git
   cd luna
   ```
2. Create production `.env`:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with secure production secrets and database passwords:
   ```env
   POSTGRES_USER=luna_prod
   POSTGRES_PASSWORD=generate-a-strong-random-password-here
   POSTGRES_DB=luna_db
   JWT_SECRET=generate-a-32-char-random-jwt-secret-string-here
   ENVIRONMENT=production
   COOKIE_SECURE=true
   COOKIE_SAMESITE=lax
   VITE_API_BASE_URL=https://api.yourdomain.com
   ```
3. Run migrations and start services:
   ```bash
   docker compose up -d --build
   docker compose exec backend alembic upgrade head
   ```
4. Configure Nginx or Caddy on the host as a reverse proxy with Let's Encrypt SSL certificates.

---

## 6. Post-Deployment Verification Checklist

Once deployed, verify the installation end-to-end:

- [ ] **Health Endpoint**: `curl -I https://your-backend.com/health` returns HTTP 200 `{"status": "ok"}`.
- [ ] **Database Connection**: User registration succeeds (`POST /api/v1/auth/register`).
- [ ] **Authentication Flow**: User login succeeds (`POST /api/v1/auth/login`) and sets `refresh_token` HttpOnly cookie.
- [ ] **Session Refresh**: Calling `POST /api/v1/auth/refresh` rotates the refresh cookie and returns a fresh access token.
- [ ] **Cycle Ingestion**: Adding a cycle observation persists to PostgreSQL.
- [ ] **ML Prediction**: Triggering a prediction produces point estimates, conformal intervals, and joint region parameters.
- [ ] **Logout Flow**: Calling `POST /api/v1/auth/logout` revokes the refresh token and clears the cookie.
- [ ] **Rate Limiting**: Repeated failed logins trigger HTTP 429 Too Many Requests after threshold.
