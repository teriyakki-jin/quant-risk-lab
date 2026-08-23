from datetime import date
from typing import Protocol

import pandas as pd


class MarketDataError(RuntimeError):
    pass


class MarketDataProvider(Protocol):
    source: str

    def get_adjusted_close(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> pd.DataFrame: ...
