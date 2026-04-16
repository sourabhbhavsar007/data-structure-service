from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./data_structure.db"
    APP_NAME: str = "Data Structure Management Service"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False


settings = Settings()
