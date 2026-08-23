from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AnalysisRequest(BaseModel):
    start_date: date = Field(alias="startDate")
    end_date: date = Field(alias="endDate")
    rolling_window: int = Field(default=20, alias="rollingWindow", ge=5, le=252)
    var_confidence: float = Field(default=0.95, alias="varConfidence", gt=0.5, lt=1)

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def validate_period(self) -> "AnalysisRequest":
        if self.end_date <= self.start_date:
            raise ValueError("endDate must be after startDate")
        if (self.end_date - self.start_date).days > 366 * 5:
            raise ValueError("analysis period cannot exceed five years")
        return self


class StressTestRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    shocks: dict[str, float] = Field(min_length=1, max_length=20)

    @field_validator("shocks")
    @classmethod
    def normalize_shocks(cls, shocks: dict[str, float]) -> dict[str, float]:
        return {symbol.strip().upper(): shock for symbol, shock in shocks.items()}


class BacktestRequest(BaseModel):
    start_date: date = Field(alias="startDate")
    end_date: date = Field(alias="endDate")
    lookback_days: int = Field(default=20, alias="lookbackDays", ge=5, le=252)
    target_volatility: float = Field(default=0.15, alias="targetVolatility", gt=0, le=1)
    rebalance_every_days: int = Field(default=5, alias="rebalanceEveryDays", ge=1, le=63)
    transaction_cost_bps: float = Field(default=5, alias="transactionCostBps", ge=0, le=100)

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def validate_period(self) -> "BacktestRequest":
        if self.end_date <= self.start_date:
            raise ValueError("endDate must be after startDate")
        if (self.end_date - self.start_date).days > 366 * 5:
            raise ValueError("backtest period cannot exceed five years")
        return self
