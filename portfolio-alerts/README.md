# Portfolio Alerts

A read-only price/portfolio monitor for a mixed crypto + stocks portfolio.

## What this is (and isn't)

**No tool can guarantee you never lose money on crypto or stocks.** This
script doesn't try to. What it does is the real, honest version of that
goal: it watches your positions and tells you when something needs your
attention, so you can react instead of finding out too late.

- It never places a trade. It only reads public prices and prints alerts.
- It needs no API keys or account credentials — both price sources are
  public, unauthenticated endpoints.
- Crypto and stocks are tracked as **separate positions with independent
  alerts**. One asset crashing only raises an alert for that asset — it
  doesn't cascade into a portfolio-wide panic in the tool's output.
- It also flags **concentration risk**: if any single position grows to
  more than `max_position_pct` of your total portfolio value, you get a
  warning. This is the Ray Dalio diversification principle in practice —
  holding many assets doesn't protect you if one of them is secretly half
  your portfolio. Real diversification means no single crash can sink the
  whole thing.

## Setup

```bash
cd portfolio-alerts
pip install -r requirements.txt
```

Edit `config.json` with your actual holdings:

```json
{
  "crypto": [
    { "symbol": "BTC_USDT", "name": "Bitcoin", "quantity": 0.05, "alert_pct": 5 }
  ],
  "stocks": [
    { "symbol": "AAPL", "name": "Apple", "quantity": 10, "alert_pct": 5 }
  ],
  "max_position_pct": 25
}
```

- `symbol` for crypto uses Crypto.com instrument names (e.g. `BTC_USDT`, `ETH_USDT`).
- `symbol` for stocks uses the plain ticker (e.g. `AAPL`, `TSLA`).
- `quantity` is how many units/shares you hold.
- `alert_pct` is how far a price can drop from its recent peak (since you
  started monitoring) before that asset triggers a crash alert.
- `max_position_pct` is the portfolio-wide concentration limit.

## Running it

```bash
python3 alerts.py            # check once and print a report
python3 alerts.py --loop     # keep checking every 5 minutes
python3 alerts.py --loop --interval 60   # check every 60 seconds instead
```

State (each asset's tracked peak price) is saved to `state.json` between
runs so drawdown alerts persist across restarts. Delete that file to reset.

## Data sources

- Crypto: Crypto.com Exchange public ticker API (`/exchange/v1/public/get-ticker`).
- Stocks: Stooq's free public quote endpoint.

Both are unauthenticated and rate-limit generously for personal use, but
if you check very frequently or track many symbols you may eventually hit
rate limits — increase `--interval` if that happens.

## Extending it

Right now alerts just print to your terminal. If you want them pushed to
you (email, Slack, SMS), the natural place to hook that in is the
`alerts` list built inside `run_once()` in `alerts.py` — loop over it and
send each string wherever you like.
