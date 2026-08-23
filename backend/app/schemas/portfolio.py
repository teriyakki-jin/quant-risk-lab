import re
from datetime import datetime, timezone
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

SYMBOL_PATTERN = re.compile(r"^[A-Z0-9.^-]{1,15}$")


class PositionInput(BaseModel):
    symbol: str
    weight: float = Field(gt=0, le=1)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, symbol: str) -> str:
        normalized = symbol.strip().upper()
        if not SYMBOL_PATTERN.fullmatch(normalized):
            raise ValueError("symbol must be a valid market ticker")
        return normalized


class PortfolioInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    base_currency: str = Field(default="USD", alias="baseCurrency")
    positions: list[PositionInput] = Field(min_length=1, max_length=20)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, name: object) -> object:
        return name.strip() if isinstance(name, str) else name

    @field_validator("base_currency")
    @classmethod
    def support_usd_only(cls, currency: str) -> str:
        normalized = currency.strip().upper()
        if normalized != "USD":
            raise ValueError("baseCurrency must be USD in v0.1")
        return normalized

    @model_validator(mode="after")
    def validate_positions(self) -> "PortfolioInput":
        symbols = [position.symbol for position in self.positions]
        if len(symbols) != len(set(symbols)):
            raise ValueError("position symbols must be unique")
        if abs(sum(position.weight for position in self.positions) - 1.0) > 1e-6:
            raise ValueError("position weights must sum to 1.0")
        return self


class PositionResponse(BaseModel):
    symbol: str
    weight: float

    model_config = ConfigDict(from_attributes=True)


class PortfolioResponse(BaseModel):
    id: UUID
    name: str
    base_currency: str = Field(serialization_alias="baseCurrency")
    positions: list[PositionResponse]
    created_at: datetime = Field(serialization_alias="createdAt")
    updated_at: datetime = Field(serialization_alias="updatedAt")

    model_config = ConfigDict(from_attributes=True, serialize_by_alias=True)

    @field_serializer("created_at", "updated_at")
    def serialize_timestamp(self, value: datetime) -> str:
        normalized = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return normalized.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
