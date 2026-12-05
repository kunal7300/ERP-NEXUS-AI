# Phase tracker

## Phase 0 · Project initialization
Verified natively on Windows with Node 24, Python 3.14 and PostgreSQL 18. Three backend tests passed, covering unavailable database handling, query-backed readiness and a live Uvicorn HTTP request. The production frontend built, ESLint passed, and generated route types passed strict TypeScript checking. A separate smoke run started both services and rendered the connected database status in the production workspace. All four Docker Compose services built and ran. The containerized workspace returned HTTP 200 and displayed live API and PostgreSQL readiness. The host already had a listener on 5432, so this checkout uses POSTGRES_PORT=55438.

Principal files include frontend/src/app/page.tsx, backend/app/main.py, both environment examples, the dependency lockfiles and docker-compose.yml. README.md contains native and container development commands.

## Phase 1 · Mock ERP
The standalone Acme service exposes six modules, seven evidence-labelled dependency edges, product pricing, historical invoices and pending orders. SQLite stores the baseline and versioned snapshots. Effective-dated tax rules feed decimal order calculations, postings, reconciliation and separate historical and projected totals. A write transaction checks the snapshot version before modifying its configuration.

Principal files include mock-erp/app/business_logic.py, seed.py, store.py, main.py and tests/test_erp.py. All 13 mock ERP tests passed. The API tests exercise discovery, configuration reads, tax scope, rounding, effective dates, invalid inputs, snapshot isolation, concurrent writes, restart persistence, immutable history and restoration. A live HTTP smoke run returned 200 from the mock ERP and passed validation on a newly created snapshot. In Compose the projected machinery order moved from 11200.00 to 11800.00 and returned to 11200.00 after restore. A separate snapshot remained available after restarting the mock ERP container.

Both Python suites emitted a Starlette TestClient deprecation warning for HTTPX. Ruff lint and formatting checks passed for both services.

## Phase 2 · Backend foundation

Verified on PostgreSQL 18. Alembic revision 0001 creates the 13 specified business tables and a workspace-bound login session table. Composite foreign keys scope references to the owning workspace. Bearer sessions store token digests, expire, and can be revoked. Local demo accounts use independently generated passwords and scrypt hashes.

The analyzer API now supports login, identity, logout, paginated change requests, creation, retrieval and revision-checked editing. Status transitions run inside the calling operation's transaction. Editing an eligible request invalidates simulation and approval evidence and writes an audit event. Active execution and terminal changes cannot be edited. The approval and execution operations themselves are scheduled for Phase 7.

All 16 backend tests passed, including a migration upgrade/downgrade/upgrade round trip in an isolated schema, schema drift check, workspace isolation at both API and database layers, role restrictions, expiration, logout, competing edits, lifecycle failure paths and approved-revision invalidation. Ruff lint and formatting passed. The test client emitted its existing HTTPX deprecation warning. The rebuilt local Compose backend migrated to 0001, seeded four accounts and accepted a live engineer login, draft creation, revision update and logout.

Principal files include backend/alembic/versions/0001_workspace_foundation.py, backend/app/models.py, api.py, services/auth.py, services/changes.py, scripts/seed_demo.py and tests/test_foundation.py. README.md documents account setup and API use.

## Remaining work
Phases 3–12 are pending. Phase 3 adds the ERP integration layer and metadata synchronization. The workspace UI currently shows readiness. Authenticated change requests are available in the analyzer API console.
