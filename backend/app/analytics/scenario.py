from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class ScenarioResult:
    portfolio_return: float
    contributions: dict[str, float]
    post_shock_weights: dict[str, float]
    largest_loss_symbol: str | None


def apply_price_shocks(weights: pd.Series, shocks: dict[str, float]) -> ScenarioResult:
    normalized_shocks = {symbol.strip().upper(): float(shock) for symbol, shock in shocks.items()}
    normalized_weights = pd.Series(
        {symbol.strip().upper(): float(weight) for symbol, weight in weights.items()}
    )
    if set(normalized_weights.index) != set(normalized_shocks):
        raise ValueError("shock symbols must exactly match portfolio symbols")
    if any(shock < -1.0 or shock > 1.0 for shock in normalized_shocks.values()):
        raise ValueError("shocks must be between -1.0 and 1.0")

    contributions = {
        symbol: float(weight * normalized_shocks[symbol])
        for symbol, weight in normalized_weights.items()
    }
    portfolio_return = float(sum(contributions.values()))
    shocked_values = {
        symbol: float(weight * (1.0 + normalized_shocks[symbol]))
        for symbol, weight in normalized_weights.items()
    }
    remaining_value = sum(shocked_values.values())
    if remaining_value <= 0:
        raise ValueError("shocks cannot eliminate the entire portfolio value")
    post_shock_weights = {
        symbol: value / remaining_value for symbol, value in shocked_values.items()
    }
    negative_contributions = {symbol: value for symbol, value in contributions.items() if value < 0}
    largest_loss_symbol = (
        min(negative_contributions, key=negative_contributions.get)
        if negative_contributions
        else None
    )
    return ScenarioResult(
        portfolio_return=portfolio_return,
        contributions=contributions,
        post_shock_weights=post_shock_weights,
        largest_loss_symbol=largest_loss_symbol,
    )
