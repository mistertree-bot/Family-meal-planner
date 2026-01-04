# Family Meal Planner v3 (Supabase Postgres + Shared Login + iPad/iPhone friendly)

This version supports:
- Breakfast + Lunch + Dinner planning
- Lunchbox-friendly lunches (excludes tag 'soup')
- Breakfast repeats allowed
- Shared household login (single password)
- Runs locally OR in the cloud
- Uses **Postgres** when `DATABASE_URL` is set (ideal for Supabase)

## 1) Deploy for family access anywhere (recommended): Streamlit Community Cloud
High level:
1) Create a Supabase Postgres project and copy your connection string
2) Put this code in a GitHub repo
3) Deploy the repo on Streamlit Cloud
4) Add `DATABASE_URL` and `APP_PASSWORD` as Streamlit secrets

### Supabase: get your connection string
In Supabase: Settings → Database → Connection string → URI  
It looks like:
`postgresql://postgres:<PASSWORD>@db.<PROJECT>.supabase.co:5432/postgres`

**Important:** append SSL requirement:
`?sslmode=require`

So final:
`postgresql://postgres:<PASSWORD>@db.<PROJECT>.supabase.co:5432/postgres?sslmode=require`

### Streamlit Cloud: set secrets
In Streamlit Cloud app → Settings → Secrets, add:

```toml
APP_PASSWORD = "your-household-password"
DATABASE_URL = "postgresql://postgres:...@db....supabase.co:5432/postgres?sslmode=require"
```

Then deploy (main file is `app.py`).

## 2) Run locally (Mac/Windows/Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

If you want local + Supabase (multi-device safe), set env var:
```bash
export DATABASE_URL="postgresql://...supabase.../postgres?sslmode=require"
export APP_PASSWORD="your-household-password"
streamlit run app.py
```

## Notes
- SQLite is **not** safe for multi-device writing over iCloud/Dropbox sync; use Postgres for family/shared.
- This app creates tables automatically on first run.
