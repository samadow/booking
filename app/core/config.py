"""
Все настройки приложения в одном месте.
Значения читаются из переменных окружения или файла .env
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "StayHub"

    # База данных (по умолчанию SQLite, чтобы проект запускался сразу)
    DATABASE_URL: str = "sqlite:///./booking.db"

    # JWT
    SECRET_KEY: str = "dev-secret-key-change-me-in-production-please"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Redis (если пусто — используется кэш в памяти)
    REDIS_URL: str = ""

    # Разрешённые адреса фронтенда через запятую
    CORS_ORIGINS: str = "*"

    # ИИ-ассистент (Groq). Ключ: https://console.groq.com
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
