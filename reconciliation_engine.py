def calculate_reconciliation(data: dict) -> dict:
    gross_sales = float(data.get("gross_sales_usd", 0.0))
    credit_sales = float(data.get("credit_sales_usd", 0.0))
    account_payments = float(data.get("account_payments_usd", 0.0))
    cash_received = float(data.get("usd_cash_received", 0.0))

    # Calculate expected cash and variance
    net_cash_sales = gross_sales - credit_sales
    expected_cash = net_cash_sales + account_payments
    cash_variance = cash_received - expected_cash

    return {
        "date": data.get("date_str"),
        "branch": data.get("branch", "MAIN"),
        "gross_sales_usd": gross_sales,
        "credit_sales_usd": credit_sales,
        "account_payments_usd": account_payments,
        "expected_cash_usd": expected_cash,
        "actual_cash_usd": cash_received,
        "cash_variance_usd": cash_variance,
        "status": "BALANCED" if cash_variance == 0 else ("SURPLUS" if cash_variance > 0 else "SHORTAGE")
    }