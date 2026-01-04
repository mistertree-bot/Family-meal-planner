import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import psycopg2
import psycopg2.extras

SQLITE_PATH = Path(__file__).parent / "mealplanner.sqlite3"

def _db_url() -> str | None:
    # Prefer Streamlit secrets if available, else env var
    try:
        import streamlit as st  # type: ignore
        if hasattr(st, "secrets") and "DATABASE_URL" in st.secrets:
            return str(st.secrets["DATABASE_URL"])
    except Exception:
        pass
    return os.environ.get("DATABASE_URL")

def using_postgres() -> bool:
    return bool(_db_url())

@contextmanager
def connect():
    url = _db_url()
    if url:
        con = psycopg2.connect(url)
        try:
            yield con
            con.commit()
        finally:
            con.close()
    else:
        con = sqlite3.connect(SQLITE_PATH)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

def init_db():
    url = _db_url()
    if url:
        _init_pg()
    else:
        _init_sqlite()

def _init_sqlite():
    with connect() as con:
        con.execute("PRAGMA foreign_keys = ON;")
        con.executescript(
            '''
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                servings INTEGER NOT NULL DEFAULT 4,
                notes TEXT,
                tags TEXT,
                cuisine TEXT,
                protein TEXT,
                prep_minutes INTEGER,
                created_at TEXT NOT NULL,

                breakfast_ok INTEGER NOT NULL DEFAULT 0,
                lunch_ok INTEGER NOT NULL DEFAULT 0,
                dinner_ok INTEGER NOT NULL DEFAULT 1,
                lunchbox_ok INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS recipe_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                ingredient TEXT NOT NULL,
                qty REAL,
                unit TEXT,
                category TEXT,
                optional INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS pantry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ingredient TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS meal_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                week_start TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS meal_plan_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_plan_id INTEGER NOT NULL,
                day_index INTEGER NOT NULL,
                meal_type TEXT NOT NULL,
                recipe_id INTEGER NOT NULL,
                FOREIGN KEY(meal_plan_id) REFERENCES meal_plans(id) ON DELETE CASCADE,
                FOREIGN KEY(recipe_id) REFERENCES recipes(id) ON DELETE RESTRICT
            );
            '''
        )

def _init_pg():
    with connect() as con:
        with con.cursor() as cur:
            cur.execute("SET timezone TO 'UTC';")
            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS recipes (
                    id BIGSERIAL PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    servings INTEGER NOT NULL DEFAULT 4,
                    notes TEXT,
                    tags TEXT,
                    cuisine TEXT,
                    protein TEXT,
                    prep_minutes INTEGER,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

                    breakfast_ok BOOLEAN NOT NULL DEFAULT FALSE,
                    lunch_ok BOOLEAN NOT NULL DEFAULT FALSE,
                    dinner_ok BOOLEAN NOT NULL DEFAULT TRUE,
                    lunchbox_ok BOOLEAN NOT NULL DEFAULT FALSE
                );
                '''
            )
            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS recipe_ingredients (
                    id BIGSERIAL PRIMARY KEY,
                    recipe_id BIGINT NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
                    ingredient TEXT NOT NULL,
                    qty DOUBLE PRECISION,
                    unit TEXT,
                    category TEXT,
                    optional BOOLEAN NOT NULL DEFAULT FALSE
                );
                '''
            )
            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS pantry (
                    id BIGSERIAL PRIMARY KEY,
                    ingredient TEXT NOT NULL UNIQUE
                );
                '''
            )
            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS meal_plans (
                    id BIGSERIAL PRIMARY KEY,
                    week_start DATE NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                '''
            )
            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS meal_plan_entries (
                    id BIGSERIAL PRIMARY KEY,
                    meal_plan_id BIGINT NOT NULL REFERENCES meal_plans(id) ON DELETE CASCADE,
                    day_index INTEGER NOT NULL,
                    meal_type TEXT NOT NULL,
                    recipe_id BIGINT NOT NULL REFERENCES recipes(id) ON DELETE RESTRICT
                );
                '''
            )
            # helpful index for reading latest plan quickly
            cur.execute("CREATE INDEX IF NOT EXISTS idx_mpe_plan_type_day ON meal_plan_entries(meal_plan_id, meal_type, day_index);")

def reset_db():
    url = _db_url()
    if url:
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("DROP TABLE IF EXISTS meal_plan_entries;")
                cur.execute("DROP TABLE IF EXISTS meal_plans;")
                cur.execute("DROP TABLE IF EXISTS pantry;")
                cur.execute("DROP TABLE IF EXISTS recipe_ingredients;")
                cur.execute("DROP TABLE IF EXISTS recipes;")
        init_db()
    else:
        with connect() as con:
            con.executescript(
                '''
                DROP TABLE IF EXISTS meal_plan_entries;
                DROP TABLE IF EXISTS meal_plans;
                DROP TABLE IF EXISTS pantry;
                DROP TABLE IF EXISTS recipe_ingredients;
                DROP TABLE IF EXISTS recipes;
                '''
            )
        init_db()

def fetchall_dict(cur):
    # For Postgres cursors
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]
