<div align="center">

# DataBridge

### **Extract. Transform. Migrate.**

**A production-oriented SaaS platform that connects read-only to MongoDB, inspects and maps BSON document structures, generates MySQL `utf8mb4` SQL files, validates integrity, and packages downloadable ZIP exports ready for cPanel phpMyAdmin.**

![Python](https://img.shields.io/badge/Python-3.12+-1677F2?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TypeScript-0284C7?style=flat-square&logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2B%20%2F%20Supabase-336791?style=flat-square&logo=postgresql&logoColor=white)
![MongoDB](https://img.shields.io/badge/Source-MongoDB%20(Read--Only)-00684A?style=flat-square&logo=mongodb&logoColor=white)
![MySQL](https://img.shields.io/badge/Target-MySQL%208%20%2F%20cPanel-00758F?style=flat-square&logo=mysql&logoColor=white)
![Docker](https://img.shields.io/badge/Deploy-Docker%20%2B%20Nginx-082B60?style=flat-square&logo=docker&logoColor=white)

</div>

---

## System Architecture

![DataBridge System Architecture](./DataBridge_Architecture.png)

> **Core Architectural Guarantee:**
> - **100% Read-Only Source Access:** DataBridge connects to MongoDB strictly in read-only mode (`readPreference=secondaryPreferred`) using bounded cursors. It **never** modifies, updates, or deletes source MongoDB records.
> - **Zero Direct cPanel MySQL Connection:** Most cPanel shared hosts restrict remote MySQL access. DataBridge instead generates a validated ZIP archive containing **`complete_import.sql.gz`** (single-file upload) and chunked `.sql.gz` files ready for direct import via **cPanel phpMyAdmin**.

---

## Key Features

### 1. Guided 4-Step Migration Workflow
1. **Connect MongoDB (Read-Only):** Supports MongoDB Atlas (`mongodb+srv://`) and self-hosted clusters (`mongodb://`), with URI validation, automatic RFC-3986 special-character password escaping, and automatic public DNS (`8.8.8.8` / `1.1.1.1`) SRV fallback when local router DNS drops SRV queries.
2. **Discover & Select Data:** Automatically discovers accessible databases and collections with concurrent document counting, pre-selecting target collections for explicit admin review and confirmation.
3. **Full-Scan Schema Inspection & Interactive Mapping:**
   - Streams **every document** in selected collections (`full_scan=True` by default, O(1) RAM) so late-appearing fields beyond document #200 are never missed.
   - Customizable table names, column names, MySQL data types, nullability, and column inclusion.
   - **Nested Objects:** Flatten into columns (`address_city`), extract into a separate 1:1 relational table, or store in a MySQL `JSON` column.
   - **Arrays (including deeply nested arrays up to depth 2):** Normalize into related child tables with parent foreign keys, or store as `JSON`.
   - **Evidence-Based Relationships:** Clearly distinguishes **Detected** (parent-child extraction), **Inferred** (verified ObjectId overlap — disabled until explicitly reviewed), and **User-Confirmed** foreign keys.
4. **Review, Execute & Monitor Live:** Confirmation modal, background Celery/async execution, deterministic `_id` checkpoint recovery, and real-time **Server-Sent Events (SSE)** progress tracking.

### 2. BSON-to-MySQL Conversion & cPanel Production Hardening
| MongoDB BSON Type | MySQL Representation | Notes |
| --- | --- | --- |
| `ObjectId` | `CHAR(24)` | Preserved as primary key or `source_mongo_id` |
| `String` | `VARCHAR(N)` / `TEXT` / `LONGTEXT` | Auto-sized + InnoDB 65,535-byte row-size guard |
| `Int32` / `Int64` | `INT` / `BIGINT` | Safe promotion across mixed integer widths |
| `Double` | `DOUBLE` | Non-finite `NaN`/`Infinity` coerced to `NULL` with warning |
| `Decimal128` | `DECIMAL(38,10)` | Exact decimal precision preserved |
| `Boolean` | `BOOLEAN` | Normalized `0`/`1` literals |
| `Date` / `Timestamp` | `DATETIME(3)` / ISO-8601 / Unix `BIGINT` | Configurable UTC conversion |
| `Binary` | `LONGBLOB` | Emitted as safe MySQL `X'...'` hex literals |
| `Nested Document` | Flattened columns / 1:1 Table / `JSON` | Configurable per migration |
| `Array` | Normalized Child Table / `JSON` | Parent-before-child ordering + FK constraints |
| `Regex` / `Code` / `UUID` | `JSON` / `CHAR(36)` | Never silently discarded; raw BSON archived in Extended JSON |

- **cPanel phpMyAdmin Ready:** Every table uses `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC`, with an automatic row-size guard preventing `#1118 Row size too large` errors on wide collections.
- **Strict 2 MB Shared-Host Safe:** Data SQL chunks are gzipped per file (`data_001.sql.gz`, `data_002.sql.gz`, …) alongside a combined **`complete_import.sql.gz`** single-file import when compact.
- **4-Category Export Validation:** Reconciles extraction, transformation, export integrity (streaming UTF-8/SQL framing checks + ZIP CRC `testzip()`), and SHA-256 checksums. Failed conversions are **never** silently skipped and never marked as cleanly completed.

### 3. Complete SaaS Management Suite
- **Dashboard:** Real-time PostgreSQL aggregates, daily migration activity chart (Recharts), latest export shortcut, audit feed, and live system health monitoring.
- **Migration History:** Search, status/database/date filters, pagination, expandable collection summaries, checkpoint-resumable retry, and audited permanent migration deletion.
- **Download Centre:** Tabs for Available, Expired, and Deleted packages; authenticated & short-lived signed downloads; retention expiry; SHA-256 verification metadata; audited deletion.
- **Migration Reports:** Detailed per-collection counts, failed/skipped record diagnostics, validation check breakdown, and file SHA-256 checksums.
- **Settings & Help:** Profile/password/session management, security & default migration thresholds, audit logs, live infrastructure health, and cPanel import documentation.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form, Zod, Recharts, Lucide Icons |
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2, PyMongo, SQLAlchemy 2, Alembic, `sqlparse`, `zipfile` / `gzip` |
| **Application DB** | PostgreSQL 16+ (compatible with Supabase, AWS RDS, or self-hosted Postgres) |
| **Async & Live Updates** | Celery, Redis (task broker, distributed migration locks, SSE pub/sub) + optional local thread runner for dev |
| **Security** | Argon2id password hashing, JWT access + rotating refresh tokens, login lockout & rate limiting, RBAC, Fernet ephemeral URI encryption, credential-redacting JSON logs |
| **Infrastructure & CI** | Docker, Docker Compose (dev + prod), Nginx (SSE & streaming ZIP proxy), GitHub Actions CI/CD |

---

## Project Structure

```text
DataBridge/
├── DataBridge_Architecture.png        # High-resolution system architecture diagram
├── docker-compose.yml                 # Local full-stack dev + optional MongoDB/MySQL test profile
├── docker-compose.prod.yml            # Production VPS / AWS Compose deployment
├── .env.example                       # Environment configuration template
├── .github/workflows/ci.yml           # CI/CD pipeline (Postgres, Redis, Mongo, MySQL, Vitest, Docker)
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── migrations/versions/           # Alembic PostgreSQL migrations (0001, 0002)
│   ├── app/
│   │   ├── main.py                    # FastAPI app, CORS, security headers, centralized error handlers
│   │   ├── api/                       # Auth, MongoDB, Migrations (+SSE), Exports, Dashboard, Settings, Notifications
│   │   ├── core/                      # Config, DB, Argon2id/JWT/Fernet security, redacting logger, Redis broker, admin CLI
│   │   ├── models/                    # SQLAlchemy PostgreSQL models
│   │   ├── mongodb/                   # URI validator, read-only client (+SRV fallback), discovery, full-scan inspector, extractor
│   │   ├── transformation/            # BSON type system, schema mapper (+merge), document transformer
│   │   ├── sql_generator/             # MySQL escaper, row-size-guarded DDL & chunked streaming DML writer
│   │   ├── validation/                # Streaming SQL validator, ZIP CRC check, 4-category reconciliation
│   │   ├── export/                    # Gzip + complete_import.sql.gz + ZIP packager & cPanel README generator
│   │   ├── services/                  # Auth, Migration, Export, Dashboard, Notification, Audit services
│   │   └── workers/                   # Celery app, resumable checkpoint pipeline runner, expiry cleanup task
│   └── tests/                         # Pytest unit + full end-to-end API suite (25 tests)
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── src/
│       ├── pages/                     # Login, Dashboard, NewMigration, MigrationMonitor, History, DownloadCentre, Report, Settings, Help
│       ├── components/                # Modular layout, dashboard, migration, history, downloads, common primitives
│       ├── services/                  # Typed API client with auto token refresh
│       ├── contexts/ & hooks/         # AuthContext, ToastContext, useMigrationProgress (SSE + polling fallback)
│       └── __tests__/                 # Vitest + Testing Library UI test suite (7 files, 9 tests)
├── workers/                           # Dedicated Celery worker Dockerfile & entrypoint
└── infrastructure/
    ├── nginx/                         # Reverse proxy tuned for SSE streaming & large ZIP downloads
    └── scripts/                       # Sample BSON seeder & real MySQL import verifier
```

---

## Quick Start

### Option 1: Docker Compose (Recommended Full Stack)

```bash
# 1. Configure environment variables
cp .env.example .env
# Edit .env and set strong SECRET_KEY, URI_ENCRYPTION_KEY, and POSTGRES_PASSWORD

# 2. Build and start PostgreSQL, Redis, FastAPI, Celery Worker, Celery Beat, Frontend & Nginx
docker compose up --build -d

# 3. Bootstrap your administrator account securely
docker compose exec backend python -m app.core.bootstrap_admin \
  --email admin@yourdomain.com \
  --name "Admin User"
```

Open **http://localhost** in your browser and sign in.

### Option 2: Local Development (Python + Node + PostgreSQL / Supabase)

```bash
# Backend setup
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows (or: source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt

# Copy .env.example to backend/.env and set DATABASE_URL (PostgreSQL / Supabase)
# Set USE_LOCAL_BACKGROUND_RUNNER=true if running locally without Redis/Celery
alembic upgrade head
python -m app.core.bootstrap_admin --email admin@yourdomain.com --name "Admin User"
uvicorn app.main:app --reload --port 8000
```

```bash
# Frontend setup (new terminal)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (API requests to `/api` are automatically proxied to `http://localhost:8000`).

---

## Importing Exports into cPanel phpMyAdmin

1. Download your completed ZIP from **Download Centre** and **unzip it once** on your computer.
2. In **cPanel → Manage My Databases**, create a MySQL database, create a MySQL user, and grant **ALL PRIVILEGES**.
3. Open **phpMyAdmin**, select your new database in the left sidebar, and open the **Import** tab (keep Format set to **SQL**).
4. **Fastest (1-file import):** Upload **`complete_import.sql.gz`** directly *(do NOT manually decompress `.sql.gz` — phpMyAdmin decompresses it automatically)*.
5. **Or step-by-step (for very large databases):** Import in exact order:
   1. `schema.sql`
   2. `data_001.sql.gz`, `data_002.sql.gz`, …
   3. `relationships.sql`

---

## Security Model

- **No Hardcoded Credentials:** Admin accounts are provisioned via CLI (`python -m app.core.bootstrap_admin`) or one-time environment variables and stored using **Argon2id** hashes.
- **Ephemeral MongoDB URI Handling:** Source MongoDB URIs are **never** written to PostgreSQL, never returned to the frontend, and automatically redacted from all logs and error responses. In-flight job URIs are encrypted ephemerally with **Fernet** and purged immediately upon completion, cancellation, or failure.
- **Access Control & Auditing:** Protected JWT access tokens with rotating refresh sessions, login rate-limiting and account lockout, RBAC (`admin` / `operator` / `viewer`), authorized/signed ZIP downloads, HTTP security headers, and full PostgreSQL audit logs.

---

## Running Automated Tests

```bash
# Backend unit + full end-to-end API suite (25 tests)
cd backend
pytest

# Frontend TypeScript check + Vitest UI tests + production bundle
cd frontend
npx tsc --noEmit
npm run test:run
npm run build
```

To verify SQL import against real MongoDB 7 + MySQL 8.4 containers locally:

```bash
docker compose --profile test-dbs up -d test-mongo test-mysql
python infrastructure/scripts/seed_sample_mongo.py --uri mongodb://localhost:27017/
python infrastructure/scripts/verify_mysql_import.py --zip path/to/DataBridge_Export.zip --password testrootpassword
```

---

## Production Deployment (Linux VPS / AWS EC2)

1. Provision a Linux VPS / AWS EC2 instance with Docker Engine & Compose v2.
2. Create a production `.env` with unique 64-char `SECRET_KEY`, Fernet `URI_ENCRYPTION_KEY`, `APP_ENV=production`, `USE_LOCAL_BACKGROUND_RUNNER=false`, restricted `CORS_ORIGINS`, and PostgreSQL / AWS RDS `DATABASE_URL`.
3. Launch behind HTTPS (AWS ALB, Cloudflare, or Certbot + Nginx):
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   docker compose -f docker-compose.prod.yml exec backend python -m app.core.bootstrap_admin --email admin@yourdomain.com --name "Platform Admin"
   ```

---

## Consistency & Scope Notes

- Long-running extractions against actively changing MongoDB databases may not reflect a single atomic point-in-time snapshot unless replica-set/sharded snapshot reads are supported; real-time change-stream sync is not part of v1.
- Count validation verifies record accounting across extraction, transformation, and SQL generation; SHA-256 checksums and optional `original_documents.json` Extended JSON archives provide content verification.

---

<div align="center">
Built for safe, reliable MongoDB-to-MySQL migrations.
</div>
