
import sqlite3
import json
import secrets
import hashlib
import uuid

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, EmailStr


router = APIRouter()
security = HTTPBearer(auto_error=False)

DB_PATH = "backend/twiggy.db"


# ---------------- DATABASE ----------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE,
            password_salt TEXT,
            password_hash TEXT,
            address TEXT,
            diet TEXT NOT NULL,
            allergens TEXT NOT NULL,
            city TEXT NOT NULL,
            budget INTEGER NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS tokens (
            token_hash TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


init_db()


# ---------------- REQUEST MODELS ----------------

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    address: str = ""
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1, le=10000)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvalTokenRequest(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1, le=10000)


# ---------------- SECURITY ----------------

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()


def create_token(user_id):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    expires = (
        datetime.now(timezone.utc) + timedelta(hours=24)
    ).isoformat()

    conn = get_db()
    conn.execute(
        "INSERT INTO tokens VALUES (?, ?, ?)",
        (token_hash, user_id, expires)
    )
    conn.commit()
    conn.close()

    return token


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    token_hash = hashlib.sha256(
        credentials.credentials.encode()
    ).hexdigest()

    conn = get_db()

    row = conn.execute("""
        SELECT users.*
        FROM users
        JOIN tokens ON users.id = tokens.user_id
        WHERE tokens.token_hash = ?
    """, (token_hash,)).fetchone()

    token_row = conn.execute("""
        SELECT expires_at FROM tokens
        WHERE token_hash = ?
    """, (token_hash,)).fetchone()

    conn.close()

    if row is None or token_row is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    expiry = datetime.fromisoformat(token_row["expires_at"])

    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=401,
            detail="Token expired"
        )

    user = dict(row)
    user["allergens"] = json.loads(user["allergens"])

    return user


# ---------------- REGISTRATION ----------------

@router.post("/api/auth/register")
def register(data: RegisterRequest):

    user_id = str(uuid.uuid4())
    salt = secrets.token_hex(16)
    password_hash = hash_password(data.password, salt)

    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO users
            (id, email, password_salt, password_hash,
             address, diet, allergens, city, budget)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            str(data.email).lower(),
            salt,
            password_hash,
            data.address,
            data.diet,
            json.dumps(data.allergens),
            data.city,
            data.budget
        ))

        conn.commit()

    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    conn.close()

    token = create_token(user_id)

    return {
        "message": "Registration successful",
        "token": token,
        "user_id": user_id
    }


# ---------------- LOGIN ----------------

@router.post("/api/auth/login")
def login(data: LoginRequest):

    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (str(data.email).lower(),)
    ).fetchone()

    conn.close()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    expected = hash_password(
        data.password,
        user["password_salt"]
    )

    if not secrets.compare_digest(
        expected,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_token(user["id"])

    return {
        "message": "Login successful",
        "token": token,
        "user_id": user["id"]
    }


# ---------------- PROFILE ----------------

@router.get("/api/auth/profile")
def profile(user=Depends(get_current_user)):

    return {
        "user_id": user["id"],
        "email": user["email"],
        "address": user["address"],
        "diet": user["diet"],
        "allergens": user["allergens"],
        "city": user["city"],
        "budget": user["budget"]
    }


# ---------------- EVALUATION TOKEN ----------------

@router.post("/api/eval/token")
def generate_eval_token(data: EvalTokenRequest):

    user_id = str(uuid.uuid4())

    conn = get_db()

    conn.execute("""
        INSERT INTO users
        (id, email, password_salt, password_hash,
         address, diet, allergens, city, budget)
        VALUES (?, NULL, NULL, NULL, '', ?, ?, ?, ?)
    """, (
        user_id,
        data.diet,
        json.dumps(data.allergens),
        data.city,
        data.budget
    ))

    conn.commit()
    conn.close()

    token = create_token(user_id)

    return {"token": token}
