# Grid Trading: a live forward test

A grid bot for Binance spot, running on paper money with a configuration that was frozen before the
first trade. There is no backtest in this repository. The whole point is to measure the strategy on
data that did not exist when it was designed.

![Live equity vs holding](docs/figures/live_equity.png)

## Why this exists

I spent a long time backtesting a grid bot. The uncomfortable lesson was that every conclusion moved
when the window moved: the same code could show +69% or −18% over two years depending on the band
width and the start date. Backtests of this family of strategies are easy to fit and hard to trust.

So I stopped tuning and started measuring forward instead.

## The setup, frozen on 30 October 2026

| | |
|---|---|
| Pair | BNB/ETH (Binance spot) |
| Bands | 1 / 2 / 3 / 4% by depth |
| Size per fill | 10% of current equity |
| Fee | 0.1% per side |
| Starting portfolio | 50% ETH, 50% BNB |
| Filters | none |
| Benchmark | simply holding the same 50/50 portfolio |

The ladder quotes one buy and one sell at a time. A fill moves one level deeper and re-anchors the
opposite side to the fill price; a fill at the deepest level rebuilds the ladder at the current price.

## Success criteria, written down before the first trade

The test runs for **60–90 days**. It passes if, at the end:

1. alpha versus holding is positive;
2. maximum drawdown is below 15%;
3. the number of fills is in the expected range (90–135 over 90 days).

Anything else — including "it is positive but the drawdown is 40%" — counts as a failure, because the
criteria were set before the result was known.

## Results so far

**Day 33 of 60–90.**

| | |
|---|---|
| Price BNB/ETH | 0.3124 → 0.3308 (+5.89%) |
| Bot | **+4.34%** |
| Hold 50/50 | +2.88% |
| Alpha | **+1.46 pp** |
| Fills | 16 |
| Max drawdown | −2.94% |
| t-statistic on daily alpha | **1.09** |

![Trades on BNB/ETH](docs/figures/live_trades.png)

*Seven buys, nine sells. The dashed lines are the average entry and the average exit: the red line
sits above the green one, which is the entire mechanism — and, when a trend arrives, the entire risk.*

## In which currency?

A headline return without a unit is meaningless. The same trades measured in three numéraires
(from the first daily close, so a few tenths below the headline):

| Currency | Bot | Hold 50/50 | Alpha |
|---|---|---|---|
| **ETH** | **+4.11%** | +2.65% | +1.46 pp |
| **BNB** | **−1.12%** | −2.51% | +1.39 pp |
| **USD** | **−21.16%** | −22.26% | +1.10 pp |

Over the same month ETH fell 24% against the dollar, so in dollar terms both the bot and the
benchmark lost about a fifth of their value. A BNB/ETH grid is neutral to BNB *versus* ETH — it is
not neutral to crypto *versus* cash, and it does nothing to protect against a market-wide decline.

What survives the change of unit is the alpha: +1.5 / +1.4 / +1.1 pp. That is the only number that
measures the strategy rather than the market.

## Status: inconclusive, and it should be

`t = 1.09` is not evidence of anything. 54% of the entire alpha came from a single day, and at the
current rate roughly 110 more days are needed before the mean alpha is two standard errors from zero.

Sixteen fills over a month cannot distinguish a working strategy from a lucky one. Publishing the
number now is the point: the criteria and the configuration are on record, so the eventual answer
cannot be rationalised after the fact.

## How the test stays honest

- **Deterministic replay.** Every run re-downloads missing 1-minute bars and replays the whole period
  from the frozen start date. A missed day repairs itself and a re-run cannot change history.
- **No re-tuning.** The band widths, the size and the pair are written in `tools/forward_test.py` and
  in `results/live_state.json`. Changing them means starting a new test.
- **Automatic.** A Windows scheduled task runs it daily and appends to `results/live_daily.csv`.

## Reproducing it

```bash
pip install -r requirements.txt
python tools/forward_test.py --pair BNBETH   # continues the paper test
python tools/plot_live.py                    # re-renders the equity chart
python tools/plot_trades.py --pair BNBETH    # re-renders the trade chart
python tools/numeraire.py                    # same result in ETH, BNB and USD
```

`results/live_daily.csv` holds the daily record, `results/live_trades.csv` every fill.

## What is in the box

```
src/fetch.py           — cached kline downloader
src/strategies.py      — the band ladder and the portfolio accounting
src/metrics.py         — drawdown, alpha vs hold, variance ratio
tools/forward_test.py  — the daily paper test
tools/plot_live.py     — equity curve against holding
tools/plot_trades.py   — every fill plotted on the price
tools/numeraire.py     — the same return in ETH, BNB and USD
tools/fetch_history.py — parallel downloader for longer histories
results/               — the live record (daily equity, fills, frozen config)
docs/figures/          — the two charts above
```

## What I expect to learn

Either the grid has a small edge over holding in this regime and it shows up in three months, or it
does not and the honest answer is that the whole family is a slow way to underperform. Both outcomes
are useful; the second one costs a month of compute instead of a year of savings.

## License

MIT. Market data comes from public Binance endpoints; no API keys are used or stored.
