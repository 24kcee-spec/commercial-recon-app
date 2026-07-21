from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum

# --- 1. CURRENCY ENGINE ---

class Currency(str, Enum):
    USD = "USD"
    ZIG = "ZiG"
    RAND = "ZAR"
    PULA = "BWP"

@dataclass
class ExchangeRates:
    zig_per_usd: float = 13.50      # Example base rate
    rand_per_usd: float = 18.20
    pula_per_usd: float = 13.60

    def convert_to_usd(self, amount: float, currency: Currency) -> float:
        if currency == Currency.USD:
            return amount
        elif currency == Currency.ZIG and self.zig_per_usd > 0:
            return amount / self.zig_per_usd
        elif currency == Currency.RAND and self.rand_per_usd > 0:
            return amount / self.rand_per_usd
        elif currency == Currency.PULA and self.pula_per_usd > 0:
            return amount / self.pula_per_usd
        return 0.0


# --- 2. TILL OPERATOR BALANCING ---

@dataclass
class TillOperatorEntry:
    operator_name: str
    till_reading: float        # System expected cash
    cash_counted: float        # Physical cash turned in
    currency: Currency = Currency.USD

    @property
    def variance(self) -> float:
        """
        Positive = Cashier has MORE cash than expected.
        Negative = Cashier is SHORT / UNDER.
        """
        return round(self.cash_counted - self.till_reading, 2)

    @property
    def variance_description(self) -> str:
        diff = abs(self.variance)
        if self.variance > 0:
            return f"{self.operator_name.upper()} MORE BY ${diff:.2f}"
        elif self.variance < 0:
            return f"{self.operator_name.upper()} SHORT BY ${diff:.2f}"
        else:
            return f"{self.operator_name.upper()} BALANCED"


# --- 3. RTGS & BANK TRANSFERS ---

@dataclass
class RTGSTransfer:
    client_name: str
    bank_name: str
    amount: float
    currency: Currency
    statement_date: Optional[str] = None


# --- 4. CORE RECONCILIATION ENGINE ---

@dataclass
class DailyReconciliation:
    date_str: str
    branch: str
    gross_sales_usd: float
    credit_sales_usd: float
    account_payments_usd: float
    
    # Lists of sub-entries
    bank_swipes_usd: Dict[str, float] = field(default_factory=dict) # e.g. {"CABS": 1200.50, "ECOBANK": 450.00}
    bank_swipes_zig: Dict[str, float] = field(default_factory=dict)
    transfers: List[RTGSTransfer] = field(default_factory=list)
    till_entries: List[TillOperatorEntry] = field(default_factory=list)
    
    # Direct Cash turned in
    usd_cash_received: float = 0.0

    # --- CALCULATED PROPERTIES ---

    @property
    def total_bank_swipes_usd(self) -> float:
        return sum(self.bank_swipes_usd.values())

    @property
    def total_bank_swipes_zig(self) -> float:
        return sum(self.bank_swipes_zig.values())

    @property
    def total_rtgs_usd(self) -> float:
        return sum(t.amount for t in self.transfers if t.currency == Currency.USD)

    @property
    def total_rtgs_zig(self) -> float:
        return sum(t.amount for t in self.transfers if t.currency == Currency.ZIG)

    @property
    def total_operator_variances_usd(self) -> float:
        return round(sum(op.variance for op in self.till_entries if op.currency == Currency.USD), 2)

    @property
    def net_expected_income_usd(self) -> float:
        """
        Gross Sales - Credit Sales + Account Payments
        """
        return self.gross_sales_usd - abs(self.credit_sales_usd) + self.account_payments_usd

    @property
    def total_non_cash_usd(self) -> float:
        """
        Bank Card Swipes + RTGS Transfers
        """
        return self.total_bank_swipes_usd + self.total_rtgs_usd

    @property
    def calculated_cash_expected_usd(self) -> float:
        """
        Net Income - Non-Cash Payments
        """
        return self.net_expected_income_usd - self.total_non_cash_usd

    @property
    def daily_cash_variance_usd(self) -> float:
        """
        Actual Cash Received - Calculated Cash Expected
        """
        return round(self.usd_cash_received - self.calculated_cash_expected_usd, 2)

    def generate_summary(self) -> dict:
        return {
            "date": self.date_str,
            "branch": self.branch,
            "net_expected_income_usd": self.net_expected_income_usd,
            "total_swipes_usd": self.total_bank_swipes_usd,
            "total_rtgs_usd": self.total_rtgs_usd,
            "total_non_cash_usd": self.total_non_cash_usd,
            "cash_expected_usd": self.calculated_cash_expected_usd,
            "cash_received_usd": self.usd_cash_received,
            "cash_variance_usd": self.daily_cash_variance_usd,
            "operator_variances": [
                {"name": op.operator_name, "variance": op.variance, "status": op.variance_description}
                for op in self.till_entries
            ]
        }


# --- TEST RUNNER ---
if __name__ == "__main__":
    op1 = TillOperatorEntry(operator_name="Teclah", till_reading=3211.47, cash_counted=3211.94)
    
    print(f"Operator 1 Status: {op1.variance_description}")
    
    recon = DailyReconciliation(
        date_str="13.07.2026",
        branch="FAZAK HOME N HYPER",
        gross_sales_usd=15000.00,
        credit_sales_usd=2943.39,
        account_payments_usd=500.00,
        bank_swipes_usd={"CABS": 1200.50, "ECOBANK": 450.00},
        transfers=[
            RTGSTransfer(client_name="Client A", bank_name="CBZ", amount=250.00, currency=Currency.USD)
        ],
        till_entries=[op1],
        usd_cash_received=10656.11
    )
    
    print("\n--- RECONCILIATION SUMMARY ---")
    summary = recon.generate_summary()
    for k, v in summary.items():
        print(f"{k}: {v}")