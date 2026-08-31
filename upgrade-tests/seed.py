#!/usr/bin/env python3
import json
import os
import subprocess
import time
from pathlib import Path

from api import get, item_by, login, post


EMAIL = "upgradeproof@example.test"
PASSWORD = "Correct-Horse-2026!"
BUDGET_ID = "60000000-0000-4000-8000-000000000001"


def operation_id(prefix, suffix=1):
    return f"{prefix}000000-0000-4000-8000-{suffix:012d}"


def compose(*args):
    command = [
        "docker", "compose", "-f", os.environ["UPGRADEPROOF_COMPOSE_FILE"],
        "-p", os.environ["UPGRADEPROOF_PROJECT"], *args,
    ]
    return subprocess.check_output(command, text=True).strip()


def runtime_evidence():
    container_id = compose("ps", "-q", "econumo")
    inspect = json.loads(subprocess.check_output(["docker", "inspect", container_id], text=True))[0]
    image_ref = inspect["Config"]["Image"]
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", image_ref], text=True))[0]
    volume = next(m for m in inspect["Mounts"] if m["Destination"] == "/app/var/db")
    return {
        "container_id": container_id,
        "image_ref": image_ref,
        "image_id": inspect["Image"],
        "repo_digests": image.get("RepoDigests", []),
        "volume_name": volume["Name"],
        "volume_destination": volume["Destination"],
    }


def main():
    registered = post("/api/v1/user/register-user", {
        "email": EMAIL, "password": PASSWORD, "name": "Upgrade Proof",
    })
    session = login(EMAIL, PASSWORD)
    token = session["token"]
    user = session["user"]
    assert registered["user"]["id"] == user["id"]
    currency_id = item_by(user["options"], "name", "currency_id")["value"]

    live = post("/api/v1/account/create-account", {
        "id": operation_id("10"), "name": "Upgrade Wallet", "currencyId": currency_id,
        "balance": "1000.00", "icon": "wallet", "folderId": "",
    }, token)["item"]
    category = post("/api/v1/category/create-category", {
        "id": operation_id("20"), "name": "Groceries", "type": "expense",
        "icon": "shopping_cart",
    }, token)["item"]
    payee = post("/api/v1/payee/create-payee", {
        "id": operation_id("30"), "name": "Upgrade Market",
    }, token)["item"]
    tag = post("/api/v1/tag/create-tag", {
        "id": operation_id("40"), "name": "#upgrade-proof",
    }, token)["item"]

    expense = post("/api/v1/transaction/create-transaction", {
        "id": operation_id("50"), "type": "expense", "amount": "123.45",
        "accountId": live["id"], "categoryId": category["id"],
        "payeeId": payee["id"], "tagId": tag["id"],
        "date": "2026-08-15 10:30:00", "description": "Upgrade groceries",
    }, token)["item"]
    income = post("/api/v1/transaction/create-transaction", {
        "id": operation_id("50", 2), "type": "income", "amount": "250.25",
        "accountId": live["id"], "payeeId": payee["id"], "tagId": tag["id"],
        "date": "2026-08-16 09:15:00", "description": "Upgrade refund",
    }, token)["item"]

    budget = post("/api/v1/budget/create-budget", {
        "id": BUDGET_ID, "name": "Upgrade Budget", "startDate": "2026-08-01",
        "currencyId": currency_id, "excludedAccounts": [],
    }, token)["item"]
    post("/api/v1/budget/set-limit", {
        "budgetId": BUDGET_ID, "elementId": category["id"],
        "period": "2026-08-01", "amount": "400.00",
    }, token)

    closed = post("/api/v1/account/create-account", {
        "id": operation_id("10", 2), "name": "Closed Cash", "currencyId": currency_id,
        "balance": "75.00", "icon": "cash", "folderId": live["folderId"],
    }, token)["item"]
    closed_expense = post("/api/v1/transaction/create-transaction", {
        "id": operation_id("50", 3), "type": "expense", "amount": "5.00",
        "accountId": closed["id"], "categoryId": category["id"],
        "payeeId": payee["id"], "tagId": tag["id"],
        "date": "2026-08-20 12:00:00", "description": "Historical cash expense",
    }, token)["item"]
    time.sleep(2)
    post("/api/v1/account/delete-account", {"id": closed["id"]}, token)

    accounts = get("/api/v1/account/get-account-list", token)["items"]
    assert item_by(accounts, "id", live["id"])["balance"] in ("1126.8", "1126.80")
    assert all(account["id"] != closed["id"] for account in accounts)

    state = {
        "user_id": user["id"], "currency_id": currency_id,
        "live_account_id": live["id"], "closed_account_id": closed["id"],
        "category_id": category["id"], "payee_id": payee["id"], "tag_id": tag["id"],
        "expense_id": expense["id"], "income_id": income["id"],
        "closed_expense_id": closed_expense["id"], "budget_id": budget["meta"]["id"],
    }
    report_dir = Path(os.environ["UPGRADEPROOF_REPORT_DIR"])
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "sentinel.json").write_text(json.dumps(state, indent=2) + "\n")
    (report_dir / "source-runtime.json").write_text(json.dumps(runtime_evidence(), indent=2) + "\n")
    print("seeded user, two accounts, three transactions, category/payee/tag, budget, and limit")
    print("source live balance: 1126.8; deleted account pre-migration balance: 70")


if __name__ == "__main__":
    main()
