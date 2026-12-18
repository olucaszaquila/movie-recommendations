from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração da aplicação, lida de variáveis de ambiente (ou de um arquivo .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://filmes:filmes@localhost:5432/filmes"
    sql_echo: bool = False

    data_dir: Path = Path("data")
    seed_usuarios: int = 500
    seed_random: int = 42


@lru_cache
def get_settings() -> Settings:
    return Settings()
