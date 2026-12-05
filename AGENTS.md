# ERP Nexus AI engineering guide
Keep Next.js UI in frontend, the FastAPI modular monolith in backend, and the independently runnable Acme demo in mock-erp. Keep business calculations separate from routing and persistence. Use Decimal for money, explicit effective dates and durable isolated snapshots. Real ERP adapters must remain read-only. Require human approval before future demo execution.

Run the commands in README.md from the indicated service directory. Run frontend lint, type checking and production build for UI edits. Run Ruff and pytest for Python changes. Exercise readiness against PostgreSQL for infrastructure changes. Update docs/progress.md with actual results after each phase. Keep credentials outside version control.
