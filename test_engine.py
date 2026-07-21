import pytest
from reconciliation_engine import DailyReconciliation, TillOperatorEntry, Currency, ExchangeRates

def test_operator_variance():
    # Test Cashier Over
    op_over = TillOperatorEntry(operator_name="Teclah", till_reading=100.00, cash_counted=105.00)
    assert op_over.variance == 5.00
    assert "MORE BY $5.00" in op_over.variance_description

    # Test Cashier Short
    op_short = TillOperatorEntry(operator_name="John", till_reading=200.00, cash_counted=180.00)
    assert op_short.variance == -20.00
    assert "SHORT BY $20.00" in op_short.variance_description

def test_daily_reconciliation_math():
    recon = DailyReconciliation(
        date_str="21.07.2026",
        branch="MAIN STORE",
        gross_sales_usd=1000.00,
        credit_sales_usd=200.00,
        account_payments_usd=50.00,
        bank_swipes_usd={"CABS": 150.00},
        usd_cash_received=700.00
    )

    # Net Expected Income = Gross (1000) - Credit (200) + Acc Payments (50) = 850
    assert recon.net_expected_income_usd == 850.00
    
    # Calculated Cash Expected = Net Income (850) - Non Cash Swipes (150) = 700
    assert recon.calculated_cash_expected_usd == 700.00
    
    # Daily Cash Variance = Cash Received (700) - Cash Expected (700) = 0.00 (Balanced)
    assert recon.daily_cash_variance_usd == 0.00

def test_currency_conversion():
    rates = ExchangeRates(zig_per_usd=13.50, rand_per_usd=18.00)
    
    # 360 Rand converted to USD @ 18.00 = $20.00
    usd_val = rates.convert_to_usd(360.00, Currency.RAND)
    assert usd_val == 20.00