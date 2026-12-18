from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração da aplicação, lida de variáveis de ambiente (ou de um arquivo .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://filmes:filmes@localhost:5432/filmes"
    sql_echo: bool = False

    # Recomendação: de quanto em quanto tempo o modelo é reconstruído (se houver dados novos)
    # e por quanto tempo uma lista de recomendações fica em cache.
    modelo_intervalo_atualizacao_s: int = 300
    cache_recomendacoes_ttl_s: int = 300
    cache_recomendacoes_max_usuarios: int = 10_000

    data_dir: Path = Path("data")
    seed_usuarios: int = 500
    seed_random: int = 42


@lru_cache
def get_settings() -> Settings:
    return Settings()
