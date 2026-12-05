# Implementation sequence
| Phase | Deliverable | Verification gate |
|---|---|---|
| 0 | Next.js shell, FastAPI readiness, PostgreSQL and Compose | Build, lint, type-check, exercise health with a real database |
| 1 | Persistent Acme mock ERP with isolated snapshots | Exercise all routes, calculations, validation, restore and persistence |
| 2 | Workspace, identity, schema and migrations | Persistence, authorization and tenant isolation tests |
| 3 | Mock and read-only ERPNext adapters | HTTP sync, provenance and connector failure tests |
| 4 | Dependency graph and risk engine | Verify cycles, impact paths and risk evidence |
| 5 | Structured requirement extraction and planning | Validate model output, ambiguity, evidence and operation policies |
| 6 | Sandbox simulation and regression results | Verify before/after evidence and a blocked faulty plan |
| 7 | Human approval, execution and rollback | Verify role, revision, idempotency, version and audit guarantees |
| 8 | Integrated workspace screens | Perform all three demonstration workflows from the browser |
| 9 | Versioned contracts and job lifecycle | Check OpenAPI, pagination, errors and bounded jobs |
| 10 | Evaluation and E2E suite | Publish observed results across at least 25 scenarios |
| 11 | Containers and CI | Run full stack and migration/seed checks |
| 12 | Customer and operator documentation | Reproduce demos and setup from a clean checkout |

Use PostgreSQL for the analyzer and a separate SQLite volume for the single-service mock ERP. Use deterministic demo reasoning when no provider credentials are available. Deliver features in dependency order and record any unverified integration explicitly.
