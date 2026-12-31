"""
OmniAI Configuration — Single source of truth for all settings.
Uses Pydantic BaseSettings to load from .env automatically.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- Gemini AI ---
    GEMINI_API_KEY: str = Field(..., description="Google Gemini API key")
    GEMINI_MODEL: str = Field("gemini-2.5-flash", description="Gemini model name")

    # --- Vanna.ai (Text-to-SQL) ---
    VANNA_API_KEY: str = Field("", description="Vanna.ai API key")
    VANNA_MODEL: str = Field("ingres_model", description="Vanna model name")

    # --- Database Type Switch ---
    DB_TYPE: str = Field("mysql", description="Which DB to query: 'mssql' or 'mysql'")

    # --- MySQL Database ---
    MYSQL_HOST: str = Field("localhost")
    MYSQL_PORT: int = Field(3306)
    MYSQL_USER: str = Field("root")
    MYSQL_PASSWORD: str = Field("satch")
    MYSQL_DBNAME: str = Field("maxim")

    # --- MSSQL Database ---
    MSSQL_SERVER: str = Field("103.185.74.188")
    MSSQL_DBNAME: str = Field("KisnaPOS")
    MSSQL_USER: str = Field("datalake")
    MSSQL_PASSWORD: str = Field("D@taLake#2026")
    MSSQL_DRIVER: str = Field("ODBC Driver 18 for SQL Server")

    # --- App Database (for conversations, drafts, etc.) ---
    APP_DB_URL: str = Field(
        "sqlite+aiosqlite:///./omniai.db",
        description="Async SQLAlchemy URL for the app's internal DB",
    )

    # --- Email (SMTP) ---
    SMTP_SERVER: str = Field("smtp.gmail.com")
    SMTP_PORT: int = Field(587)
    SMTP_USER: str = Field("")
    SMTP_PASSWORD: str = Field("")

    # --- ElevenLabs (Optional — voice features) ---
    ELEVENLABS_API_KEY: Optional[str] = Field(None)

    # --- ChromaDB ---
    CHROMA_PERSIST_DIR: str = Field("./chroma_db")

    # --- Application ---
    DEBUG: bool = Field(True)
    PORT: int = Field(8000)
    APP_SECRET_KEY: str = Field("omniai-secret-key-change-me")

    @property
    def mysql_connection_string(self) -> str:
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DBNAME}"
        )

    @property
    def mssql_odbc_conn_str(self) -> str:
        return (
            f"Driver={{{self.MSSQL_DRIVER}}};"
            f"Server={self.MSSQL_SERVER};"
            f"Database={self.MSSQL_DBNAME};"
            f"UID={self.MSSQL_USER};"
            f"PWD={self.MSSQL_PASSWORD};"
            f"TrustServerCertificate=yes;"
        )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Singleton instance
settings = Settings()
