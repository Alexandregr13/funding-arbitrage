"""Coinalyze API client for funding rate data.

API docs: https://coinalyze.net/api/
Complementary to Coinglass - different data granularity and exchange coverage.
"""

import httpx

from .config import Config

# Coinalyze exchange codes
EXCHANGE_MAP = {
    "Binance": "B",
    "Bybit": "Y",
    "OKX": "O",
    "dYdX": "X",
    "Bitget": "E",
    "HTX": "H",
}

# Coinalyze symbol format: BTCUSD_PERP.B (symbol_PERP.exchange_code)
SYMBOL_MAP = {
    "BTC": "BTCUSD_PERP",
    "ETH": "ETHUSD_PERP",
    "SOL": "SOLUSD_PERP",
    "ARB": "ARBUSD_PERP",
    "OP": "OPUSD_PERP",
    "AVAX": "AVAXUSD_PERP",
    "MATIC": "MATICUSD_PERP",
    "DOGE": "DOGEUSD_PERP",
    "XRP": "XRPUSD_PERP",
    "ADA": "ADAUSD_PERP",
    "LINK": "LINKUSD_PERP",
    "DOT": "DOTUSD_PERP",
    "UNI": "UNIUSD_PERP",
    "AAVE": "AAVEUSD_PERP",
}


class CoinalyzeClient:
    """Client for Coinalyze API."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.base_url = config.coinalyze_base_url
        self.headers = {
            "accept": "application/json",
            "api_key": config.coinalyze_api_key,
        }

    async def _get(self, endpoint: str, params: dict | None = None) -> list | dict:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}{endpoint}",
                headers=self.headers,
                params=params or {},
            )
            resp.raise_for_status()
            return resp.json()

    def _build_symbols(self, symbols: list[str], exchanges: list[str]) -> str:
        """Build Coinalyze symbol string like 'BTCUSD_PERP.B,BTCUSD_PERP.Y'."""
        parts = []
        for sym in symbols:
            base = SYMBOL_MAP.get(sym)
            if not base:
                continue
            for exch in exchanges:
                code = EXCHANGE_MAP.get(exch)
                if code:
                    parts.append(f"{base}.{code}")
        return ",".join(parts)

    async def get_current_funding_rates(self) -> list[dict]:
        """Get current predicted funding rates.

        Returns list of:
        {
            "symbol": "BTC",
            "exchange": "Binance",
            "rate": 0.0001,
            "annualized_pct": ...
        }
        """
        symbols_str = self._build_symbols(
            self.config.symbols, self.config.exchanges
        )
        if not symbols_str:
            return []

        raw = await self._get(
            "/predicted-funding-rate",
            params={"symbols": symbols_str},
        )

        results = []
        if not isinstance(raw, list):
            return results

        for item in raw:
            coinalyze_symbol = item.get("symbol", "")
            rate = item.get("value")
            if rate is None:
                continue

            # Parse symbol: "BTCUSD_PERP.B" -> symbol="BTC", exchange="Binance"
            parsed = self._parse_symbol(coinalyze_symbol)
            if not parsed:
                continue

            symbol, exchange = parsed
            annualized = float(rate) * 3 * 365 * 100

            results.append({
                "symbol": symbol,
                "exchange": exchange,
                "rate": float(rate),
                "rate_bps": float(rate) * 10_000,
                "annualized_pct": round(annualized, 2),
                "source": "coinalyze",
            })

        return results

    async def get_funding_rate_history(
        self, symbol: str, exchange: str, interval: str = "8hour"
    ) -> list[dict]:
        """Get historical funding rate for a symbol on an exchange."""
        base = SYMBOL_MAP.get(symbol)
        code = EXCHANGE_MAP.get(exchange)
        if not base or not code:
            return []

        raw = await self._get(
            "/funding-rate-history",
            params={
                "symbols": f"{base}.{code}",
                "interval": interval,
            },
        )
        return raw if isinstance(raw, list) else []

    def _parse_symbol(self, coinalyze_symbol: str) -> tuple[str, str] | None:
        """Parse 'BTCUSD_PERP.B' -> ('BTC', 'Binance')."""
        if "." not in coinalyze_symbol:
            return None
        base_part, exch_code = coinalyze_symbol.rsplit(".", 1)

        # Reverse lookup
        symbol = None
        for sym, mapped in SYMBOL_MAP.items():
            if mapped == base_part:
                symbol = sym
                break

        exchange = None
        for exch, code in EXCHANGE_MAP.items():
            if code == exch_code:
                exchange = exch
                break

        if symbol and exchange:
            return symbol, exchange
        return None
