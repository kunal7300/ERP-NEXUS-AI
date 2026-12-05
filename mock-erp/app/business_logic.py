from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TaxChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    module: Literal["tax"] = "tax"
    category: str
    rate: Decimal = Field(ge=0, le=100, decimal_places=2)
    effective_date: date
    expected_version: int = Field(ge=1)


def money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def price_order(order: dict, catalog: dict, rules: list[dict]) -> dict:
    subtotal = tax = Decimal(0)
    for line in order["lines"]:
        product = catalog[line["sku"]]
        net = Decimal(product["price"]) * line["quantity"]
        applicable = [
            r
            for r in rules
            if r["category"] == product["category"] and r["effective_date"] <= order["date"]
        ]
        rule = max(applicable, key=lambda item: item["effective_date"])
        subtotal += net
        tax += Decimal(money(net * Decimal(rule["rate"]) / 100))
    return {"subtotal": money(subtotal), "tax": money(tax), "total": money(subtotal + tax)}


def postings(invoice: dict) -> list[dict]:
    return [
        {"invoice": invoice["id"], "account": account, "debit": debit, "credit": credit}
        for account, debit, credit in [
            ("receivable", invoice["total"], "0.00"),
            ("revenue", "0.00", invoice["subtotal"]),
            ("tax_payable", "0.00", invoice["tax"]),
        ]
    ]


def report(rows: list[dict]) -> dict:
    return {
        field: money(sum((Decimal(row[field]) for row in rows), Decimal(0)))
        for field in ("subtotal", "tax", "total")
    }


def validate(state: dict, baseline: dict) -> dict:
    transactions = state["transactions"]
    historical = transactions["invoices"]
    previews = [
        {"id": order["id"], **price_order(order, state["catalog"], state["rules"])}
        for order in transactions["orders"]
    ]
    ledger = transactions["ledger"] + [entry for row in previews for entry in postings(row)]
    expected_ledger = [entry for row in historical + previews for entry in postings(row)]

    def ledger_key(entry):
        return (entry["invoice"], entry["account"], entry["debit"], entry["credit"])

    balanced = sorted(map(ledger_key, ledger)) == sorted(map(ledger_key, expected_ledger)) and all(
        Decimal(row["total"]) == Decimal(row["subtotal"]) + Decimal(row["tax"])
        for row in historical + previews
    )
    payments = transactions["payments"]
    invoice_ids = {row["id"] for row in historical}
    reconciled = all(p["invoice"] in invoice_ids for p in payments) and all(
        sum(Decimal(p["amount"]) for p in payments if p["invoice"] == row["id"])
        == Decimal(row["total"])
        for row in historical
    )
    checks = {
        "historical_records_unchanged": transactions == baseline["transactions"],
        "ledger_balanced": balanced,
        "payments_reconciled": reconciled,
    }
    return {
        "version": state["version"],
        "passed": all(checks.values()),
        "checks": checks,
        "projected_orders": previews,
        "posted_report": report(historical),
        "projected_report": report(previews),
    }
