#!/usr/bin/env python3
import json
import os
from decimal import Decimal
from pathlib import Path

from api import get, item_by, login
from seed import EMAIL, PASSWORD, runtime_evidence


def amount(value):
    return Decimal(str(value))


def main():
    report_dir = Path(os.environ["UPGRADEPROOF_REPORT_DIR"])
    state = json.loads((report_dir / "sentinel.json").read_text())
    source_runtime = json.loads((report_dir / "source-runtime.json").read_text())
    target_runtime = runtime_evidence()
    (report_dir / "target-runtime.json").write_text(json.dumps(target_runtime, indent=2) + "\n")

    assert target_runtime["container_id"] != source_runtime["container_id"]
    assert target_runtime["image_id"] != source_runtime["image_id"]
    assert target_runtime["volume_name"] == source_runtime["volume_name"]

    session = login(EMAIL, PASSWORD)
    token = session["token"]
    user = session["user"]
    assert user["id"] == state["user_id"]
    assert user["email"] == EMAIL and user["name"] == "Upgrade Proof"

    accounts = get("/api/v1/account/get-account-list", token)["items"]
    live = item_by(accounts, "id", state["live_account_id"])
    assert live["name"] == "Upgrade Wallet"
    assert live["currency"]["id"] == state["currency_id"]
    assert amount(live["balance"]) == Decimal("1126.80")
    assert all(account["id"] != state["closed_account_id"] for account in accounts)

    categories = get("/api/v1/category/get-category-list", token)["items"]
    category = item_by(categories, "id", state["category_id"])
    assert (category["name"], category["type"], category["icon"]) == (
        "Groceries", "expense", "shopping_cart",
    )
    assert item_by(get("/api/v1/payee/get-payee-list", token)["items"], "id", state["payee_id"])["name"] == "Upgrade Market"
    assert item_by(get("/api/v1/tag/get-tag-list", token)["items"], "id", state["tag_id"])["name"] == "#upgrade-proof"

    transactions = get(
        f"/api/v1/transaction/get-transaction-list?accountId={state['live_account_id']}", token,
    )["items"]
    expense = item_by(transactions, "id", state["expense_id"])
    assert (expense["type"], amount(expense["amount"]), expense["date"], expense["description"]) == (
        "expense", Decimal("123.45"), "2026-08-15 10:30:00", "Upgrade groceries",
    )
    assert (expense["categoryId"], expense["payeeId"], expense["tagId"]) == (
        state["category_id"], state["payee_id"], state["tag_id"],
    )
    income = item_by(transactions, "id", state["income_id"])
    assert (income["type"], amount(income["amount"]), income["date"], income["description"]) == (
        "income", Decimal("250.25"), "2026-08-16 09:15:00", "Upgrade refund",
    )
    assert (income["payeeId"], income["tagId"]) == (state["payee_id"], state["tag_id"])

    budget = get(
        f"/api/v1/budget/get-budget?id={state['budget_id']}&date=2026-08-01", token,
    )["item"]
    assert budget["meta"]["id"] == state["budget_id"]
    assert budget["meta"]["name"] == "Upgrade Budget"
    member_ids = {entry["id"] for entry in budget["filters"]["accounts"]}
    assert member_ids == {state["live_account_id"], state["closed_account_id"]}

    groceries = item_by(budget["structure"]["elements"], "id", state["category_id"])
    assert amount(groceries["budgeted"]) == Decimal("400")
    tagged = item_by(budget["structure"]["elements"], "id", state["tag_id"])
    assert amount(tagged["spent"]) == Decimal("128.45")
    child = item_by(tagged["children"], "id", state["category_id"])
    assert amount(child["spent"]) == Decimal("128.45")

    usd = item_by(budget["balances"], "currencyId", state["currency_id"])
    assert amount(usd["income"]) == Decimal("1325.25")
    assert amount(usd["expenses"]) == Decimal("198.45")

    print("verified login, entity identities, exact live balance, and transaction relationships")
    print("verified v1.4 budget membership and limit semantics")
    print("verified deleted-account zeroing through exact budget aggregates")
    print(f"persistent volume retained: {target_runtime['volume_name']}")


if __name__ == "__main__":
    main()
