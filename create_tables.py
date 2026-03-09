from sqlalchemy import Table, Column, Integer, String, MetaData
from database import engine

metadata = MetaData()

customers = Table(
    "customers",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String),
    Column("email", String),
)

metadata.create_all(engine)

print("Database tables created")