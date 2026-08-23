from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from app.data.providers.base import MarketDataError


class YahooMarketDataProvider:
    source = "yahoo-finance"

    def get_adjusted_close(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> pd.DataFrame:
        try:
            raw = yf.download(
                symbols,
                start=start_date.isoformat(),
                end=(end_date + timedelta(days=1)).isoformat(),
                auto_adjust=False,
                progress=False,
                threads=False,
            )
        except Exception as error:
            raise MarketDataError("Yahoo Finance request failed") from error
        if raw.empty:
            raise MarketDataError("Yahoo Finance returned no price data")

        field = "Adj Close" if "Adj Close" in raw.columns.get_level_values(0) else "Close"
        prices = raw[field]
        if isinstance(prices, pd.Series):
            prices = prices.to_frame(name=symbols[0])
        prices.columns = [str(column).upper() for column in prices.columns]
        missing = set(symbols) - set(prices.columns)
        if missing:
            raise MarketDataError(f"Missing prices for: {', '.join(sorted(missing))}")
        prices = prices.reindex(columns=symbols).dropna(how="any")
        if prices.empty:
            raise MarketDataError("No common trading dates were available")
        prices.index = pd.DatetimeIndex(prices.index).tz_localize(None)
        return prices.astype(float)
