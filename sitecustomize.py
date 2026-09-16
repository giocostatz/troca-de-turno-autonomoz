"""Route the app's existing sqlite3.connect calls to Supabase PostgreSQL."""
import os
import sqlite3
from db_compat import connect

supabase_url = os.environ.get("SUPABASE_DATABASE_URL", "").strip()
if supabase_url:
    os.environ["DATABASE_URL"] = supabase_url

sqlite3.connect = connect
