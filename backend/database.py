# ════════════════════════════════════════════
#  database.py  —  PostgreSQL connection
# ════════════════════════════════════════════
#
#  ▸ Edit DATABASE_URL below with your credentials
#    Format: postgresql://USER:PASSWORD@HOST:PORT/DB_NAME
#
#  ▸ Example:
#    DATABASE_URL = "postgresql://postgres:secret@localhost:5432/edunexus"

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DATABASE_URL = "postgresql://postgres:post%40bha17@localhost:5432/edunexus"

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


# Dependency — use in route functions with: db: Session = Depends(get_db)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()