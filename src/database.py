from contextlib import closing
import psycopg2
import os
from dotenv import load_dotenv
load_dotenv()

def connect_db():
    # One short-lived connection per operation: a cached global goes stale
    # when a serverless instance is paused.
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg2.connect(url)
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )

def init_db():
    with closing(connect_db()) as conn, conn, conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS User_Emails (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) unique NOT NULL,
                refresh_token TEXT ,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

def save_token(email, token_json):
    with closing(connect_db()) as conn, conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO User_Emails (email, refresh_token) VALUES (%s, %s) ON CONFLICT (email) DO UPDATE SET refresh_token = EXCLUDED.refresh_token",
            (email, token_json),
        )

def get_token(email):
    with closing(connect_db()) as conn, conn, conn.cursor() as cur:
        cur.execute("SELECT refresh_token FROM User_Emails WHERE email = %s", (email,))
        row = cur.fetchone()
        return row[0] if row else None

if __name__ == "__main__":
    init_db()
