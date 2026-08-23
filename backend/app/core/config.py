from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "QuantRisk Lab API"
    database_url: str = "postgresql+psycopg://quant:quant@localhost:15433/quant_risk_lab"
    cors_origins: str = "http://localhost:5174,http://localhost:3001"

    model_config = SettingsConfigDict(env_file=".env", env_prefix="QRL_", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
