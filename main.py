from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import openpyxl
import os

from database import init_db, save_daily_recon, create_user, get_user, verify_password, DB_NAME
from reconciliation_engine import DailyReconciliation, TillOperatorEntry, RTGSTransfer, Currency

app = FastAPI(title="Commercial Reconciliation API", version="1.0.0")

@app.on_event("startup")
def startup_event():
    init_db()

# --- AUTH DATA MODELS ---
class UserRegister(BaseModel):
    username: str
    password: str
    role: Optional[str] = "cashier"

class UserLogin(BaseModel):
    username: str
    password: str

# --- AUTH API ENDPOINTS ---
@app.post("/api/auth/signup")
def register_user(data: UserRegister):
    success = create_user(data.username, data.password, data.role)
    if not success:
        raise HTTPException(status_code=400, detail="Username already exists")
    return {"message": "User created successfully! You can now sign in."}

@app.post("/api/auth/login")
def login_user(data: UserLogin):
    user = get_user(data.username)
    if not user or not verify_password(data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"message": "Login successful", "username": user["username"], "role": user["role"]}

# --- UI HOME ROUTE ---
@app.get("/", response_class=HTMLResponse)
def get_web_app():
    return FileResponse("index.html")

# --- RECONCILIATION DATA MODELS ---
class TillOperatorInput(BaseModel):
    operator_name: str
    till_reading: float
    cash_counted: float
    currency: Optional[str] = "USD"

class RTGSTransferInput(BaseModel):
    client_name: str
    bank_name: str
    amount: float
    currency: Optional[str] = "USD"
    statement_date: Optional[str] = None

class ReconciliationInput(BaseModel):
    date_str: str
    branch: str
    gross_sales_usd: float
    credit_sales_usd: float
    account_payments_usd: float
    usd_cash_received: float
    bank_swipes_usd: Dict[str, float] = {}
    bank_swipes_zig: Dict[str, float] = {}
    transfers: List[RTGSTransferInput] = []
    till_entries: List[TillOperatorInput] = []

# --- RECONCILIATION API ENDPOINTS ---
@app.post("/api/reconcile")
def calculate_and_save_reconciliation(data: ReconciliationInput):
    till_objects = [
        TillOperatorEntry(
            operator_name=t.operator_name,
            till_reading=t.till_reading,
            cash_counted=t.cash_counted,
            currency=Currency(t.currency)
        ) for t in data.till_entries
    ]
    
    transfer_objects = [
        RTGSTransfer(
            client_name=tr.client_name,
            bank_name=tr.bank_name,
            amount=tr.amount,
            currency=Currency(tr.currency),
            statement_date=tr.statement_date
        ) for tr in data.transfers
    ]

    recon = DailyReconciliation(
        date_str=data.date_str,
        branch=data.branch,
        gross_sales_usd=data.gross_sales_usd,
        credit_sales_usd=data.credit_sales_usd,
        account_payments_usd=data.account_payments_usd,
        bank_swipes_usd=data.bank_swipes_usd,
        bank_swipes_zig=data.bank_swipes_zig,
        transfers=transfer_objects,
        till_entries=till_objects,
        usd_cash_received=data.usd_cash_received
    )

    summary = recon.generate_summary()

    db_payload = data.dict()
    db_payload["date"] = data.date_str
    save_daily_recon(db_payload)

    return {"message": "Saved successfully!", "summary": summary}

@app.get("/api/export-excel/{date_str}")
def export_to_excel(date_str: str):
    template_path = "FAZAK_RECONCILIATION_MASTER_TEMPLATE.xlsx"
    if not os.path.exists(template_path):
        raise HTTPException(status_code=404, detail="Master template file not found.")

    output_filename = f"RECONCILIATION_{date_str.replace('.', '_')}.xlsx"
    wb = openpyxl.load_workbook(template_path)
    ws_cover = wb['COVERPAGE']
    ws_cover['E2'] = date_str
    wb.save(output_filename)

    return FileResponse(
        path=output_filename, 
        filename=output_filename, 
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )