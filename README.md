# ERP Nexus AI
ERP change review workspace for Acme Industries, a fictional manufacturer. The workspace shows live service health. The analyzer API supports workspace-scoped authentication and revisioned change requests, and the mock ERP supports isolated future-dated tax changes. See [phase status](docs/progress.md) for verified capabilities.

## Development
With Docker Desktop running, use `docker compose up --build` in the repository root. Open http://localhost:3000 for the workspace or http://localhost:8000/docs for the analyzer API. The health endpoint executes a PostgreSQL query and returns HTTP 503 if the database is unreachable. The default PostgreSQL credentials are for local demonstration.

For native development use Node 22.13+ and Python 3.14. Start PostgreSQL with `docker compose up -d postgres` or configure an existing database via backend/.env (see backend/.env.example). From the root create a virtual environment with `python -m venv .venv` and activate it. Install `python -m pip install -r backend/requirements-dev.lock`. From backend run `alembic upgrade head` and then `python -m uvicorn app.main:app --reload`. In frontend run `npm ci` and `npm run dev`. Override the API origin using frontend/.env.local if required.

## Verification
In frontend run `npm run lint`, `npm run typecheck` and `npm run build`. In backend run `python -m ruff check .`, `python -m ruff format --check .` and `python -m pytest -q`. Set TEST_DATABASE_URL to a dedicated PostgreSQL test database. Its user needs permission to create a schema. The foundation tests migrate a unique temporary schema up, down and up again and remove that schema on teardown.

## Acme mock ERP
From mock-erp run `python -m uvicorn app.main:app --port 8001` using the development environment above. Visit http://localhost:8001/docs for interactive requests. By default the service stores its baseline and snapshots in data/acme.sqlite3. Set MOCK_ERP_DB to override the location. Compose persists this file in the acme volume.

1. Read GET /modules and GET /dependencies to inspect the six modules and seven directed relationships. GET /transactions includes the product catalog, posted invoices, ledger entries, completed payments, pending orders and posted totals.
2. Call POST /sandbox/snapshots and copy the returned id. Call POST /sandbox/{id}/validate to see the initial projection.
3. Send the JSON below to POST /sandbox/{id}/changes. A write must supply the current snapshot version. Conflicting updates return HTTP 409.
4. Validate again. Order SO-201 contains two pumps at ₹5,000 each. The fixture changes its projected total from ₹11,200 to ₹11,800. Compare the supplies order and posted report across both responses.
5. POST /sandbox/{id}/restore returns the snapshot to its original configuration and advances its version. GET /config/tax always reads the baseline.

```json
{"category":"machinery","rate":"18","effective_date":"2027-01-10","expected_version":1}
```

Rates are fictional. The demo closes the posted invoice period through its latest invoice date. It rejects earlier or same-day configuration changes. Financial reports distinguish posted totals from projections. The local mock service has no authentication and Compose binds its published port to loopback.

Run `python -m pytest -q` from mock-erp to exercise the mock API. Run the two Python suites separately because each service has its own app package.

If another local PostgreSQL instance already uses port 5432, put `POSTGRES_PORT=55438` in a repository-root .env file before starting Compose. Container services use the internal port 5432. A native analyzer connecting to that container must use port 55438 in DATABASE_URL.

## Analyzer accounts and change requests

Compose applies Alembic migrations before starting the analyzer. To provision a fresh local demo, run `docker compose exec backend python -m scripts.seed_demo`. In native development run `python -m scripts.seed_demo` from backend. The command creates the acme workspace and prints a unique generated password for each new account. Save the passwords in your password manager. Re-running the command preserves accounts and passwords. The seed command requires APP_ENV=development.

| Account | Phase 2 access |
|---|---|
| engineer@acme.example | Create, list, read and edit workspace change requests |
| viewer@acme.example | List and read workspace change requests |
| approver@acme.example | Read workspace change requests. Review actions arrive with the approval workflow. |
| admin@acme.example | Read workspace change requests. Connection administration arrives with the integration layer. |

Open the [analyzer API console](http://localhost:8000/docs). Submit the account email, generated password and workspace slug `acme` to `POST /api/v1/auth/login`. Use **Authorize** to enter the returned access token. Sessions last 60 minutes by default, are bound to one workspace, and are revoked by `POST /api/v1/auth/logout`. Configure the lifetime with SESSION_MINUTES. Use HTTPS when serving the API beyond loopback.

An engineer can submit the following body to `POST /api/v1/changes`. A new draft starts at revision 1.

```json
{"title":"Review machinery tax","requirement":"Raise the machinery tax rate to 18% for future orders."}
```

Read the draft with `GET /api/v1/changes/{id}`. Submit a title or requirement and `expected_revision` to `PATCH /api/v1/changes/{id}`. A conflicting revision returns 409. An accepted edit increments the revision, returns the request to draft and invalidates previous simulation and approval evidence in the same transaction. An identical edit leaves the revision unchanged. The API derives workspace ownership from the authenticated session. Workflow transitions are reserved for the corresponding analysis, simulation and review operations in later phases.
