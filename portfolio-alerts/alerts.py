#!/usr/bin/env python3
"""
Portfolio price/alert monitor for a crypto + stocks portfolio.

Crypto and stocks are tracked as separate positions with independent
alerts (per Ray Dalio's diversification principle: uncorrelated assets
so one crash doesn't take the whole portfolio with it). A concentration
warning flags any single position that has grown too large a share of
the total, since an oversized position defeats diversification even if
you technically "hold" many assets.

This is a READ-ONLY monitor. It does not place trades, does not need
API keys, and cannot guarantee against losses -- nothing can.
"""
import argparse
import csv
import io
import json
import sys
import time
from pathlib import Path

import requests

CRYPTO_TICKER_URL = "https://api.crypto.com/exchange/v1/public/get-ticker"
STOCK_QUOTE_URL = "https://stooq.com/q/l/"

DEFAULT_CONFIG = Path(__file__).parent / "config.json"
DEFAULT_STATE = Path(__file__).parent / "state.json"


def load_config(path):
    with open(path) as f:
        return json.load(f)


def load_state(path):
    if Path(path).exists():
        with open(path) as f:
            return json.load(f)
    return {}


def save_state(path, state):
    with open(path, "w") as f:
        json.dump(state, f, indent=2)


def fetch_crypto_price(symbol):
    resp = requests.get(
        CRYPTO_TICKER_URL, params={"instrument_name": symbol}, timeout=10
    )
    resp.raise_for_status()
    data = resp.json()["result"]["data"][0]
    if data.get("last"):
        return float(data["last"])
    # fall back to bid/ask midpoint if no last-trade price is reported
    return (float(data["best_bid"]) + float(data["best_ask"])) / 2


def fetch_stock_price(symbol):
    resp = requests.get(
        STOCK_QUOTE_URL,
        params={"s": f"{symbol}.us", "f": "sd2t2ohlcv", "h": "", "e": "csv"},
        timeout=10,
    )
    resp.raise_for_status()
    row = next(csv.DictReader(io.StringIO(resp.text)))
    if row["Close"] in ("N/D", ""):
        raise ValueError(f"no quote available for {symbol}")
    return float(row["Close"])


def check_asset(asset, price, state, bucket_name):
    """Update peak-drawdown state for one asset and return any alert text."""
    key = f"{bucket_name}:{asset['symbol']}"
    entry = state.setdefault(key, {"peak": price})
    entry["peak"] = max(entry["peak"], price)
    entry["last_price"] = price

    drawdown_pct = (entry["peak"] - price) / entry["peak"] * 100
    threshold = asset.get("alert_pct", 5)
    if drawdown_pct >= threshold:
        return (
            f"[CRASH] {asset['name']} ({asset['symbol']}) is down "
            f"{drawdown_pct:.1f}% from its recent peak of {entry['peak']:.2f} "
            f"(now {price:.2f}) -- threshold {threshold}%"
        )
    return None


def run_once(config, state):
    alerts = []
    rows = []  # (bucket, name, symbol, price, value)

    for asset in config.get("crypto", []):
        try:
            price = fetch_crypto_price(asset["symbol"])
        except Exception as exc:
            print(f"warning: could not fetch {asset['symbol']}: {exc}", file=sys.stderr)
            continue
        alert = check_asset(asset, price, state, "crypto")
        if alert:
            alerts.append(alert)
        rows.append(("crypto", asset["name"], asset["symbol"], price, price * asset["quantity"]))

    for asset in config.get("stocks", []):
        try:
            price = fetch_stock_price(asset["symbol"])
        except Exception as exc:
            print(f"warning: could not fetch {asset['symbol']}: {exc}", file=sys.stderr)
            continue
        alert = check_asset(asset, price, state, "stocks")
        if alert:
            alerts.append(alert)
        rows.append(("stocks", asset["name"], asset["symbol"], price, price * asset["quantity"]))

    total_value = sum(r[4] for r in rows)
    max_position_pct = config.get("max_position_pct", 25)

    print(f"\n=== Portfolio report ({time.strftime('%Y-%m-%d %H:%M:%S')}) ===")
    for bucket in ("crypto", "stocks"):
        bucket_rows = [r for r in rows if r[0] == bucket]
        bucket_value = sum(r[4] for r in bucket_rows)
        bucket_share = (bucket_value / total_value * 100) if total_value else 0
        print(f"\n{bucket.upper()} -- {bucket_value:,.2f} total ({bucket_share:.1f}% of portfolio)")
        for _, name, symbol, price, value in bucket_rows:
            position_pct = (value / total_value * 100) if total_value else 0
            flag = "  <-- concentrated" if position_pct > max_position_pct else ""
            print(f"  {name:12s} {symbol:10s} price={price:>12,.2f}  value={value:>12,.2f}  ({position_pct:5.1f}%){flag}")
            if position_pct > max_position_pct:
                alerts.append(
                    f"[CONCENTRATION] {name} ({symbol}) is {position_pct:.1f}% of the "
                    f"portfolio, above the {max_position_pct}% limit -- a single crash "
                    f"here would hit the whole portfolio harder than intended"
                )

    print(f"\nTOTAL PORTFOLIO VALUE: {total_value:,.2f}")

    if alerts:
        print("\n--- ALERTS ---")
        for a in alerts:
            print(a)
    else:
        print("\nNo alerts.")

    return alerts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="path to config.json")
    parser.add_argument("--state", default=DEFAULT_STATE, help="path to state.json (tracks peaks between runs)")
    parser.add_argument("--loop", action="store_true", help="keep checking on an interval instead of running once")
    parser.add_argument("--interval", type=int, default=300, help="seconds between checks when --loop is set")
    args = parser.parse_args()

    config = load_config(args.config)
    state = load_state(args.state)

    if not args.loop:
        run_once(config, state)
        save_state(args.state, state)
        return

    try:
        while True:
            run_once(config, state)
            save_state(args.state, state)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
