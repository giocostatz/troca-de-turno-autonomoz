"""Route the app's existing sqlite3.connect calls to PostgreSQL when DATABASE_URL is configured."""
import sqlite3
from db_compat import connect
sqlite3.connect = connect
