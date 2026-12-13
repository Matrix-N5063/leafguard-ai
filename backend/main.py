import os
import json
import hashlib
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, UploadFile, HTTPException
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
    else:
        print("⚠️ GEMINI_API_KEY missing in backend/.env")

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
                        password_hash TEXT NOT NULL
                    )
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS scan_history (
                        id SERIAL PRIMARY KEY,
                        filename TEXT,
                        disease TEXT,
                        confidence REAL,
                        organic TEXT,
                        chemical TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS organic TEXT")
                cur.execute("ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS chemical TEXT")
            conn.commit()
            print("✅ Connected to Neon PostgreSQL!")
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
                "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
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
            return {"name": row[0], "email": row[1]}
    finally:
        db_pool.putconn(conn)

@app.post("/predict")
async def predict_leaf(file: UploadFile = File(...)):
    if not ai_client:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY not configured in backend/.env")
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
                        "INSERT INTO scan_history (filename, disease, confidence, organic, chemical) VALUES (%s, %s, %s, %s, %s)",
                        (file.filename, disease, confidence, organic, chemical)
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
async def get_history():
    if not db_pool:
        return {"history": []}
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, filename, disease, confidence, organic, chemical, created_at FROM scan_history ORDER BY id DESC LIMIT 15")
            rows = cur.fetchall()
            return {
                "history": [
                    {
                        "id": r[0],
                        "filename": r[1],
                        "disease": r[2],
                        "confidence": r[3],
                        "organic": r[4] or "Isolate plant and apply organic neem oil spray.",
                        "chemical": r[5] or "Apply copper-based fungicide if symptoms spread.",
                        "timestamp": str(r[6]).split(".")[0]
                    }
                    for r in rows
                ]
            }
    finally:
        db_pool.putconn(conn)
