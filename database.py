import psycopg2
from psycopg2.extras import RealDictCursor
import json
import hashlib
from typing import Dict, Any, Optional

# IPv4 Pooler connection string for Supabase (Resolves DNS/IPv6 ISP issues)
SUPABASE_DB_URL = "postgresql://postgres.udcaikqjehrdbdkdzltv:Kudakwashe%4010%23%24@aws-0-eu-north-1.pooler.supabase.com:6543/postgres"

SALT = "apex_secure_salt_2026"

def hash_password(password: str) -> str:
    """Enterprise-grade SHA-256 PBKDF2 password hashing."""
    return hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        SALT.encode('utf-8'),
        100000
    ).hex()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies plain password against stored hash."""
    return hash_password(plain_password) == hashed_password

def get_connection():
    return psycopg2.connect(SUPABASE_DB_URL)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Create Cloud Users Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(100) UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            role VARCHAR(50) NOT NULL DEFAULT 'cashier',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    # Create Cloud Reconciliation Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_reconciliations (
            id SERIAL PRIMARY KEY,
            date_str VARCHAR(50) UNIQUE NOT NULL,
            branch VARCHAR(100) NOT NULL,
            gross_sales_usd DOUBLE PRECISION DEFAULT 0.0,
            credit_sales_usd DOUBLE PRECISION DEFAULT 0.0,
            account_payments_usd DOUBLE PRECISION DEFAULT 0.0,
            usd_cash_received DOUBLE PRECISION DEFAULT 0.0,
            bank_swipes_usd_json TEXT,
            bank_swipes_zig_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    # Seed Default Admin Account in Cloud DB
    admin_pass = hash_password("admin123")
    cursor.execute("""
        INSERT INTO users (username, hashed_password, role) 
        VALUES (%s, %s, %s)
        ON CONFLICT (username) DO NOTHING;
    """, ("admin", admin_pass, "admin"))

    conn.commit()
    cursor.close()
    conn.close()
    print("✅ Successfully connected to Supabase Cloud Database & Tables Initialized!")

def create_user(username: str, password_raw: str, role: str = "cashier") -> bool:
    """Registers a new user directly into the Supabase Cloud DB"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        hashed = hash_password(password_raw)
        cursor.execute("INSERT INTO users (username, hashed_password, role) VALUES (%s, %s, %s)", (username, hashed, role))
        conn.commit()
        return True
    except psycopg2.IntegrityError:
        return False
    finally:
        cursor.close()
        conn.close()

def get_user(username: str) -> Optional[Dict[str, Any]]:
    """Fetches user details from Supabase Cloud DB for login validation"""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("SELECT username, hashed_password, role FROM users WHERE username = %s", (username,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    if row:
        return dict(row)
    return None

def save_daily_recon(recon_data: Dict[str, Any]):
    """Saves daily reconciliation summaries to Supabase Cloud DB"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO daily_reconciliations (
            date_str, branch, gross_sales_usd, credit_sales_usd,
            account_payments_usd, usd_cash_received,
            bank_swipes_usd_json, bank_swipes_zig_json
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (date_str) DO UPDATE SET
            gross_sales_usd = EXCLUDED.gross_sales_usd,
            credit_sales_usd = EXCLUDED.credit_sales_usd,
            account_payments_usd = EXCLUDED.account_payments_usd,
            usd_cash_received = EXCLUDED.usd_cash_received,
            bank_swipes_usd_json = EXCLUDED.bank_swipes_usd_json,
            bank_swipes_zig_json = EXCLUDED.bank_swipes_zig_json;
    ''', (
        recon_data.get('date_str', recon_data.get('date', '')),
        recon_data.get('branch', 'MAIN'),
        recon_data.get('gross_sales_usd', 0.0),
        recon_data.get('credit_sales_usd', 0.0),
        recon_data.get('account_payments_usd', 0.0),
        recon_data.get('usd_cash_received', 0.0),
        json.dumps(recon_data.get('bank_swipes_usd', {})),
        json.dumps(recon_data.get('bank_swipes_zig', {}))
    ))

    conn.commit()
    cursor.close()
    conn.close()

if __name__ == "__main__":
    init_db()