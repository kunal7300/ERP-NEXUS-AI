from .business_logic import postings, price_order


def baseline_state() -> dict:
    catalog = {
        "PUMP-10": {"name": "Hydraulic pump", "category": "machinery", "price": "5000.00"},
        "BOLT-06": {"name": "Steel fastener kit", "category": "supplies", "price": "49.95"},
    }
    rules = [
        {"category": category, "rate": rate, "effective_date": "2020-01-01"}
        for category, rate in [("machinery", "12"), ("supplies", "5")]
    ]

    def order(identifier, day, sku, quantity):
        return {"id": identifier, "date": day, "lines": [{"sku": sku, "quantity": quantity}]}

    invoices = []
    for posted in [
        order("INV-100", "2025-12-14", "PUMP-10", 1),
        order("INV-101", "2025-12-16", "BOLT-06", 3),
    ]:
        invoices.append({**posted, **price_order(posted, catalog, rules)})
    transactions = {
        "orders": [
            order("SO-201", "2027-01-10", "PUMP-10", 2),
            order("SO-202", "2027-01-12", "BOLT-06", 10),
        ],
        "invoices": invoices,
        "payments": [
            {"id": f"PAY-{i}", "invoice": row["id"], "amount": row["total"]}
            for i, row in enumerate(invoices, 100)
        ],
        "ledger": [entry for row in invoices for entry in postings(row)],
    }
    return {
        "company": "Acme Industries",
        "currency": "INR",
        "version": 1,
        "catalog": catalog,
        "rules": rules,
        "transactions": transactions,
    }


MODULES = {
    key: {"id": key, "name": name, "criticality": criticality}
    for key, name, criticality in [
        ("tax", "Tax configuration", "high"),
        ("sales", "Sales orders", "medium"),
        ("invoices", "Invoices", "high"),
        ("accounting", "Accounting", "high"),
        ("payments", "Payments", "high"),
        ("reports", "Financial reports", "medium"),
    ]
}
DEPENDENCIES = [
    {
        "source": source,
        "target": target,
        "type": kind,
        "description": description,
        "evidence_id": f"ACME-DEP-{index:02}",
        "discovery_source": "Acme synthetic process catalog",
    }
    for index, (source, target, kind, description) in enumerate(
        [
            (
                "tax",
                "sales",
                "configuration",
                "Order estimates select the category rate by order date.",
            ),
            (
                "tax",
                "invoices",
                "calculation",
                "Invoice lines round category tax before aggregation.",
            ),
            ("tax", "accounting", "posting", "Tax amounts determine tax payable credits."),
            ("sales", "invoices", "document", "Order lines supply invoice quantities and prices."),
            (
                "invoices",
                "payments",
                "reconciliation",
                "Completed payments settle posted invoice totals.",
            ),
            ("invoices", "reports", "aggregation", "Invoice totals feed posted sales reporting."),
            ("accounting", "reports", "aggregation", "Ledger entries support financial reporting."),
        ],
        1,
    )
]
