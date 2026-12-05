# Phase tracker

## Phase 0 · Project initialization
Verified natively on Windows with Node 24, Python 3.14 and PostgreSQL 18. Three backend tests passed, covering unavailable database handling, query-backed readiness and a live Uvicorn HTTP request. The production frontend built, ESLint passed, and generated route types passed strict TypeScript checking. A separate smoke run started both services and rendered the connected database status in the production workspace. All four Docker Compose services built and ran. The containerized workspace returned HTTP 200 and displayed live API and PostgreSQL readiness. The host already had a listener on 5432, so this checkout uses POSTGRES_PORT=55438.

Principal files include frontend/src/app/page.tsx, backend/app/main.py, both environment examples, the dependency lockfiles and docker-compose.yml. README.md contains native and container development commands.

## Phase 1 · Mock ERP
The standalone Acme service exposes six modules, seven evidence-labelled dependency edges, product pricing, historical invoices and pending orders. SQLite stores the baseline and versioned snapshots. Effective-dated tax rules feed decimal order calculations, postings, reconciliation and separate historical and projected totals. A write transaction checks the snapshot version before modifying its configuration.

Principal files include mock-erp/app/business_logic.py, seed.py, store.py, main.py and tests/test_erp.py. All 13 mock ERP tests passed. The API tests exercise discovery, configuration reads, tax scope, rounding, effective dates, invalid inputs, snapshot isolation, concurrent writes, restart persistence, immutable history and restoration. A live HTTP smoke run returned 200 from the mock ERP and passed validation on a newly created snapshot. In Compose the projected machinery order moved from 11200.00 to 11800.00 and returned to 11200.00 after restore. A separate snapshot remained available after restarting the mock ERP container.

Both Python suites emitted a Starlette TestClient deprecation warning for HTTPX. Ruff lint and formatting checks passed for both services.

## Remaining work
Phases 2–12 are pending. The next milestone introduces the analyzer persistence model, migrations, identity and workspace isolation. The production ERP adapter, analysis orchestration and human approval workflow belong to later phases. The mock ERP is for local synthetic data only.
