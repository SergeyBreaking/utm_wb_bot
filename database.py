from contextlib import contextmanager
import psycopg2
from sqlalchemy import create_engine, Column, Integer, String, BigInteger
from sqlalchemy.orm import declarative_base, sessionmaker

db_url = "postgresql+psycopg2://utm_generate:S3tIMW7mIhhaVDmx2uECefBuU@94.124.78.52:5433/utm_generate"
engine = create_engine(db_url, pool_size=100, max_overflow=25, pool_recycle=60, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
Base = declarative_base()


def create_all_tables():
    Base.metadata.create_all(engine)


@contextmanager
def session_scope():
    session = Session()
    try:
        yield session
        session.commit()
    except:
        session.rollback()
        raise
    finally:
        session.close()


class Shops(Base):
    __tablename__ = 'shops'
    id = Column(BigInteger, primary_key=True)
    name = Column(String)
    wb_shop_id = Column(Integer)
