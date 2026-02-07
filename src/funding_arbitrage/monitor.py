"""Main funding rate monitor - aggregates data from Coinglass and Coinalyze.

Usage:
    export COINGLASS_API_KEY=your_key
    export COINALYZE_API_KEY=your_key
    python -m funding_arbitrage.monitor
"""

import asyncio
import logging
import sys
from datetime import datetime, timezone

from .arbitrage_detector import detect_opportunities, format_opportunities_table
from .coinalyze_client import CoinalyzeClient
from .coinglass_client import CoinglassClient
from .config import Config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("funding_monitor.log"),
    ],
)
logger = logging.getLogger(__name__)


async def fetch_all_funding_rates(config: Config) -> list[dict]:
    """Fetch funding rates from both Coinglass and Coinalyze, merge and deduplicate."""
    coinglass = CoinglassClient(config)
    coinalyze = CoinalyzeClient(config)

    all_rates: list[dict] = []

    # Fetch from both sources concurrently
    cg_task = asyncio.create_task(_safe_fetch(coinglass.get_funding_rates(), "Coinglass"))
    ca_task = asyncio.create_task(
        _safe_fetch(coinalyze.get_current_funding_rates(), "Coinalyze")
    )

    cg_rates, ca_rates = await asyncio.gather(cg_task, ca_task)

    # Use Coinglass as primary, Coinalyze as fallback/validation
    seen: set[tuple[str, str]] = set()

    for rate in cg_rates:
        key = (rate["symbol"], rate["exchange"])
        if key not in seen:
            rate["source"] = "coinglass"
            all_rates.append(rate)
            seen.add(key)

    for rate in ca_rates:
        key = (rate["symbol"], rate["exchange"])
        if key not in seen:
            all_rates.append(rate)
            seen.add(key)

    logger.info(
        "Fetched %d rates (Coinglass: %d, Coinalyze: %d)",
        len(all_rates), len(cg_rates), len(ca_rates),
    )
    return all_rates


async def _safe_fetch(coro, source: str) -> list[dict]:
    """Fetch with error handling."""
    try:
        return await coro
    except Exception as e:
        logger.warning("Failed to fetch from %s: %s", source, e)
        return []


async def run_once(config: Config) -> list:
    """Run one monitoring cycle."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    logger.info("=== Funding Rate Scan @ %s ===", now)

    rates = await fetch_all_funding_rates(config)

    if not rates:
        logger.warning("No funding rate data received")
        return []

    # Detect opportunities
    opportunities = detect_opportunities(
        rates,
        min_spread_bps=config.min_funding_spread_bps,
        min_annualized_pct=config.min_annualized_return_pct,
    )

    table = format_opportunities_table(opportunities)
    logger.info("\n%s", table)

    if opportunities:
        logger.info("Found %d arbitrage opportunities!", len(opportunities))
        for opp in opportunities[:5]:
            logger.info("  -> %s", opp)

    return opportunities


async def run_loop(config: Config) -> None:
    """Run continuous monitoring loop."""
    logger.info("Starting funding rate monitor (interval: %ds)", config.poll_interval_seconds)
    logger.info("Exchanges: %s", ", ".join(config.exchanges))
    logger.info("Symbols: %s", ", ".join(config.symbols))
    logger.info(
        "Thresholds: min spread %.1f bps, min annualized %.1f%%",
        config.min_funding_spread_bps,
        config.min_annualized_return_pct,
    )

    while True:
        try:
            await run_once(config)
        except Exception as e:
            logger.error("Monitor error: %s", e, exc_info=True)

        await asyncio.sleep(config.poll_interval_seconds)


def main() -> None:
    config = Config()

    if not config.coinglass_api_key and not config.coinalyze_api_key:
        logger.error(
            "No API keys configured! Set COINGLASS_API_KEY and/or COINALYZE_API_KEY"
        )
        sys.exit(1)

    asyncio.run(run_loop(config))


if __name__ == "__main__":
    main()
