import os
import uvicorn
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, Optional

import database
import reconciliation_engine

# Initialize FastAPI App
app = FastAPI(title="Commercial Multi-Currency Reconciliation System")

# Pydantic Schemas for API Requests
class UserRegister(BaseModel):
    username: str
    password: str
    role: Optional[str] = "cashier"

class UserLogin(BaseModel):
    username: str
    password: str

class ReconSubmission(BaseModel):
    date_str: str
    branch: Optional[str] = "MAIN"
    gross_sales_usd: float = 0.0
    credit_sales_usd: float = 0.0
    account_payments_usd: float = 0.0
    usd_cash_received: float = 0.0
    bank_swipes_usd: Optional[Dict[str, float]] = {}
    bank_swipes_zig: Optional[Dict[str, float]] = {}

# Startup Event: Ensure Cloud Tables Exist
@app.on_event("startup")
def startup_event():
    try:
        database.init_db()
        print("✅ Startup: Connected to Supabase Cloud Database successfully.")
    except Exception as e:
        print(f"⚠️ Startup Warning: Could not connect to database on launch: {e}")

# Serve Web Frontend (Index.html)
@app.get("/", response_class=HTMLResponse)
async def read_index():
    if os.path.exists("index.html"):
        return FileResponse("index.html")
    return HTMLResponse("<h1>Apex Recon API is Running!</h1><p>index.html not found in root directory.</p>")

# Authentication Endpoints
@app.post("/api/register")
async def register(user: UserRegister):
    success = database.create_user(user.username, user.password, user.role)
    if not success:
        raise HTTPException(status_code=400, detail="Username already exists.")
    return {"status": "success", "message": f"User '{user.username}' created successfully."}

@app.post("/api/login")
async def login(user: UserLogin):
    db_user = database.get_user(user.username)
    if not db_user or not database.verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    return {
        "status": "success", 
        "username": db_user["username"], 
        "role": db_user["role"]
    }

# Reconciliation Processing Endpoint
@app.post("/api/reconcile")
async def process_reconciliation(data: ReconSubmission):
    try:
        recon_dict = data.dict()
        
        # Calculate totals using engine logic
        summary = reconciliation_engine.calculate_reconciliation(recon_dict)
        
        # Save record to Supabase DB
        database.save_daily_recon(recon_dict)
        
        return {
            "status": "success",
            "message": "Reconciliation processed and saved to cloud database.",
            "summary": summary
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing reconciliation: {str(e)}")

# Dynamic Server Entry point for Render Cloud Deployment
if __name__ == "__main__":
    # Render assigns dynamic port numbers via environment variables
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)