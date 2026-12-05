import os
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .business_logic import TaxChange, report, validate
from .seed import DEPENDENCIES, MODULES
from .store import MissingSnapshot, Store


def create_app(path: Path) -> FastAPI:
    store = Store(path)

    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        yield

    app = FastAPI(title="Acme Industries demo ERP", lifespan=lifespan)

    @app.exception_handler(MissingSnapshot)
    async def missing(request: Request, error: MissingSnapshot):
        return JSONResponse({"detail": "Unknown sandbox snapshot"}, status_code=404)

    @app.get("/health")
    def health():
        return {"status": "ready", "company": store.read()["company"]}

    @app.get("/modules")
    def modules():
        return list(MODULES.values())

    @app.get("/modules/{module}")
    def module_info(module: str):
        if module not in MODULES:
            raise HTTPException(404, "Unknown ERP module")
        return MODULES[module]

    @app.get("/dependencies")
    def dependencies():
        return DEPENDENCIES

    @app.get("/transactions")
    def transactions():
        state = store.read()
        return {
            **state["transactions"],
            "catalog": state["catalog"],
            "currency": state["currency"],
            "posted_report": report(state["transactions"]["invoices"]),
        }

    @app.get("/config/{module}")
    def config(module: str):
        module_info(module)
        state = store.read()
        policies = {
            "tax": {"rules": state["rules"]},
            "sales": {"price_catalog": state["catalog"]},
            "invoices": {"rounding": "ROUND_HALF_UP", "decimal_places": 2},
            "accounting": {"accounts": ["receivable", "revenue", "tax_payable"]},
            "payments": {"settlement_key": "invoice"},
            "reports": {"currency": state["currency"], "basis": "posted invoices"},
        }
        return {"module": module, "version": state["version"], "configuration": policies[module]}

    @app.post("/sandbox/snapshots", status_code=201)
    def snapshot():
        identifier = store.snapshot()
        return {"id": identifier, "version": store.read(identifier)["version"]}

    @app.post("/sandbox/{identifier}/changes")
    def change(identifier: UUID, change: TaxChange):
        def apply(state, original):
            if change.expected_version != state["version"]:
                raise HTTPException(409, "Snapshot version has changed")
            if change.category not in {p["category"] for p in state["catalog"].values()}:
                raise HTTPException(422, "Unknown product category")
            day = change.effective_date.isoformat()
            if day <= max(row["date"] for row in state["transactions"]["invoices"]):
                raise HTTPException(422, "Effective date must follow the closed invoice period")
            rules = [
                r
                for r in state["rules"]
                if (r["category"], r["effective_date"]) != (change.category, day)
            ]
            state["rules"] = rules + [
                {"category": change.category, "effective_date": day, "rate": str(change.rate)}
            ]
            return state

        result = store.update(str(identifier), apply)
        return {"id": identifier, "version": result["version"], "rules": result["rules"]}

    @app.post("/sandbox/{identifier}/validate")
    def validation(identifier: UUID):
        return validate(store.read(str(identifier)), store.read())

    @app.post("/sandbox/{identifier}/restore")
    def restore(identifier: UUID):
        result = store.update(str(identifier), lambda current, original: original)
        return {"id": identifier, "version": result["version"], "rules": result["rules"]}

    return app


app = create_app(Path(os.environ.get("MOCK_ERP_DB", "data/acme.sqlite3")))
