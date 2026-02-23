from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# 1. Create the SQLite Database File
# This will create a file named 'rehab.db' in your project folder.
SQLALCHEMY_DATABASE_URL = "sqlite:///./rehab.db"

# 2. Create the Engine
# check_same_thread=False is needed only for SQLite
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# 3. Create the SessionLocal class
# Each instance of this class will be a database session.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Create the Base class
# All our database models (tables) will inherit from this.
Base = declarative_base()