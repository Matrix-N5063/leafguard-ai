import os
import json
import hashlib
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types
import psycopg2
from psycopg2 import pool
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

ai_client = None
db_pool = None

class AuthRequest(BaseModel):
    name: str = ""
    email: str
    password: str

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global ai_client, db_pool
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        ai_client = genai.Client(api_key=api_key)
        print("✅ Connected to Trained Gemini Vision AI API!")

    db_url = os.getenv("DATABASE_URL")
    if db_url:
        db_pool = psycopg2.pool.SimpleConnectionPool(1, 10, dsn=db_url)
        conn = db_pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        name TEXT,
                        email TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        scan_count INTEGER DEFAULT 0,
                        last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS scan_count INTEGER DEFAULT 0")
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP")

                cur.execute("""
                    CREATE TABLE IF NOT EXISTS scan_history (
                        id SERIAL PRIMARY KEY,
                        user_name TEXT,
                        user_email TEXT,
                        filename TEXT,
                        disease TEXT,
                        confidence REAL,
                        organic TEXT,
                        chemical TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS user_name TEXT")
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS user_email TEXT")
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS organic TEXT")
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS chemical TEXT")
            conn.commit()
            print("✅ Connected to Neon PostgreSQL with User Tracking!")
        finally:
            db_pool.putconn(conn)
    yield
    if db_pool:
        db_pool.closeall()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/register")
async def register_user(req: AuthRequest):
    if not db_pool:
        return {"name": req.name or req.email.split("@")[0], "email": req.email}
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s", (req.email,))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="Email already registered. Please sign in.")
            display_name = req.name or req.email.split("@")[0]
            cur.execute(
                "INSERT INTO users (name, email, password_hash, scan_count, last_login) VALUES (%s, %s, %s, 0, CURRENT_TIMESTAMP)",
                (display_name, req.email, hash_pw(req.password))
            )
        conn.commit()
        return {"name": display_name, "email": req.email}
    finally:
        db_pool.putconn(conn)

@app.post("/login")
async def login_user(req: AuthRequest):
    if not db_pool:
        return {"name": req.email.split("@")[0], "email": req.email}
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT name, email FROM users WHERE email = %s AND password_hash = %s",
                (req.email, hash_pw(req.password))
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=401, detail="Invalid email or password.")
            cur.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE email = %s", (req.email,))
        conn.commit()
        return {"name": row[0], "email": row[1]}
    finally:
        db_pool.putconn(conn)

@app.post("/predict")
async def predict_leaf(
    file: UploadFile = File(...),
    user_email: str = Form("anonymous"),
    user_name: str = Form("Guest")
):
    if not ai_client:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY not configured")
    try:
        image_bytes = await file.read()
        mime_type = file.content_type or "image/jpeg"

        prompt = (
            "You are an expert agricultural plant pathologist. Analyze this leaf photo and return ONLY valid JSON "
            "with exact keys: "
            '{"disease": "Plant Name - Disease Name (or Healthy)", "confidence": 95.0, '
            '"organic": "Specific organic treatment in 1-2 sentences", '
            '"chemical": "Specific chemical fungicide/pesticide treatment in 1-2 sentences"}'
        )

        response = ai_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )

        result = json.loads(response.text)
        disease = result.get("disease", "Unknown Plant Condition")
        confidence = round(float(result.get("confidence", 85.0)), 1)
        organic = result.get("organic", "Prune affected leaves and apply organic neem oil.")
        chemical = result.get("chemical", "Apply a broad-spectrum copper fungicide.")

        if db_pool:
            conn = db_pool.getconn()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO scan_history (user_name, user_email, filename, disease, confidence, organic, chemical)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (user_name, user_email, file.filename, disease, confidence, organic, chemical)
                    )
                    cur.execute(
                        "UPDATE users SET scan_count = COALESCE(scan_count, 0) + 1 WHERE email = %s",
                        (user_email,)
                    )
                conn.commit()
            finally:
                db_pool.putconn(conn)

        return {
            "filename": file.filename,
            "predictions": [{
                "disease": disease,
                "confidence": confidence,
                "organic": organic,
                "chemical": chemical,
                "treatment": f"Organic: {organic} | Chemical: {chemical}"
            }]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history")
async def get_history(user_email: str = None):
    if not db_pool:
        return {"history": []}
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            if user_email:
                cur.execute(
                    "SELECT id, user_name, user_email, filename, disease, confidence, organic, chemical, created_at FROM scan_history WHERE user_email = %s ORDER BY id DESC LIMIT 20",
                    (user_email,)
                )
            else:
                cur.execute(
                    "SELECT id, user_name, user_email, filename, disease, confidence, organic, chemical, created_at FROM scan_history ORDER BY id DESC LIMIT 20"
                )
            rows = cur.fetchall()
            return {
                "history": [
                    {
                        "id": r[0],
                        "user_name": r[1] or "Guest",
                        "user_email": r[2] or "anonymous",
                        "filename": r[3],
                        "disease": r[4],
                        "confidence": r[5],
                        "organic": r[6] or "Isolate plant and apply organic neem oil spray.",
                        "chemical": r[7] or "Apply copper-based fungicide if symptoms spread.",
                        "timestamp": str(r[8]).split(".")[0]
                    }
                    for r in rows
                ]
            }
    finally:
        db_pool.putconn(conn)
