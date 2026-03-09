from sqlalchemy import insert
from database import engine
from create_tables import customers

data = {"name": "John", "email": "john@example.com"}

with engine.connect() as conn:
    conn.execute(insert(customers), [data])
    conn.commit()

print("Data inserted")