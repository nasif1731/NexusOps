"""Database configuration for ChatOps."""

import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session


class DatabaseConfig:
    """Database configuration management."""

    # Default to SQLite for development, PostgreSQL for production
    DEFAULT_DB_URL = "sqlite:///nexusops_chatops.db"

    @classmethod
    def get_database_url(cls) -> str:
        """Get database URL from environment or use default."""
        db_url = os.getenv("DATABASE_URL")
        if db_url:
            return db_url
        
        # Use SQLite in project root for development
        db_path = Path(__file__).parent.parent.parent.parent / "nexusops_chatops.db"
        return f"sqlite:///{db_path}"

    @classmethod
    def create_engine(cls, database_url: str = None):
        """Create SQLAlchemy engine."""
        url = database_url or cls.get_database_url()
        
        # SQLite-specific options
        if url.startswith("sqlite"):
            return create_engine(
                url,
                connect_args={"check_same_thread": False},
                echo=os.getenv("SQL_ECHO", "false").lower() == "true",
            )
        
        # PostgreSQL-specific options
        return create_engine(
            url,
            echo=os.getenv("SQL_ECHO", "false").lower() == "true",
            pool_pre_ping=True,  # Test connections before using
        )

    @classmethod
    def create_session_factory(cls, engine):
        """Create SQLAlchemy session factory."""
        return sessionmaker(
            bind=engine,
            expire_on_commit=False,
        )


class DatabaseManager:
    """Manages database connections and sessions."""

    def __init__(self, database_url: str = None):
        """
        Initialize database manager.
        
        Args:
            database_url: Optional database URL. If None, uses default/env.
        """
        self.database_url = database_url or DatabaseConfig.get_database_url()
        self.engine = DatabaseConfig.create_engine(self.database_url)
        self.SessionFactory = DatabaseConfig.create_session_factory(self.engine)

    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionFactory()

    def init_db(self):
        """Create all database tables."""
        from nexusops.chatops.db.models import Base
        Base.metadata.create_all(self.engine)

    def drop_all(self):
        """Drop all tables (development only)."""
        from nexusops.chatops.db.models import Base
        Base.metadata.drop_all(self.engine)

    def close(self):
        """Close all connections."""
        self.engine.dispose()


# Global database manager instance
_db_manager = None


def get_db_manager(database_url: str = None) -> DatabaseManager:
    """Get or create the global database manager."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(database_url)
    return _db_manager


def get_session() -> Session:
    """Get a new database session from global manager."""
    return get_db_manager().get_session()
