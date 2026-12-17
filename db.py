import os

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://localhost/durable_exec_demo?sslmode=disable"
)
engine = create_engine(make_url(DATABASE_URL).set(drivername="postgresql+psycopg"))
