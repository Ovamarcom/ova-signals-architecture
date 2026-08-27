# ova-signals-architecture

[![test](https://github.com/Ovamarcom/ova-signals-architecture/actions/workflows/test.yml/badge.svg)](https://github.com/Ovamarcom/ova-signals-architecture/actions/workflows/test.yml)

Architecture notes and standalone code examples for a Telegram crypto-signal
**delivery and measurement system**. This repository documents *engineering
patterns* — message formatting, R accounting, trailing-stop state machines, and
confidence calibration. **It contains none of the real source code, thresholds,
or configuration.** Every example here is written from scratch and runs on
embedded fake data.

> **Disclaimer** — This is an engineering demonstration of delivery
> infrastructure and measurement integrity. It is **not** a trading system, not
> a signal service, and **not financial advice**. Nothing here is intended to
> help anyone make money in markets. The value on display is *software
> reliability and honest measurement*, not trading returns.

---

## What

A production system that delivers crypto trading signals to a Telegram audience
and tracks their outcomes. Verified characteristics of the real system:

- Spot-only signals.
- 560+ subscribers.
- Bilingual message formatting.
- 4-target take-profit structure (TP1–TP4).
- Calibrated confidence scoring.
- Partial-win classification.
- Trailing-stop ladder.
- Atomic trade-close path.

This repo explains **how** those pieces are engineered and, more importantly,
**how outcomes are measured honestly** — which is where most public signal
channels quietly fall apart.

## Why

The interesting engineering problem here is not "picking trades." It is
**measurement integrity**: once you publish targets and stops to an audience,
you are making claims that a database has to be able to reconcile against
reality. If your accounting silently credits the best price a trade ever touched,
or fumbles partial fills, your reported performance becomes fiction — usually
flattering fiction.

The centerpiece document, [`docs/honest-r-accounting.md`](docs/honest-r-accounting.md),
is a case study in three real measurement bugs, why they inflate results, and how
to account correctly.

## Architecture

```mermaid
flowchart LR
    A[Market data feed] --> B[Signal engine]
    B --> C[Risk & R accounting]
    C --> D[Telegram publisher]
    C --> E[(Tracking DB)]
    D --> E
    E -->|outcome reconciliation| C
```

- **Market data feed** — price input the signal engine reads from.
- **Signal engine** — produces a candidate signal: entry zone, four targets, a
  stop, and a confidence score.
- **Risk & R accounting** — normalizes everything into **R** (risk units) and is
  the single source of truth for outcome math.
- **Telegram publisher** — renders the bilingual message and posts it.
- **Tracking DB** — durable record of every signal and its realized outcome;
  reconciled against live price to close trades atomically.

## Key engineering decisions

- **Everything is denominated in R.** Absolute prices are for display; all
  performance math uses risk units so results are comparable across assets and
  position sizes. See [`examples/r_accounting.py`](examples/r_accounting.py).
- **Exit-based accounting, never high-water-mark.** A trade's result is what you
  could actually realize at the exit, given the fills that occurred — *not* the
  most favorable target the price ever brushed.
- **Partial fills are first-class.** TP1–TP4 can each close a fraction of the
  position; the realized R is the weighted sum of the closed fractions plus
  whatever remains at the final stop or trailing stop.
- **The close path is atomic.** A trade transitions to a closed state exactly
  once. No double-credit, no half-closed limbo if the process restarts.
- **Confidence is calibrated, not asserted.** Confidence scores are checked
  against realized outcomes rather than taken at face value. The calibration
  mechanism itself is intentionally not detailed here.

## Examples in this repo

| File | Pattern demonstrated |
| --- | --- |
| [`examples/r_accounting.py`](examples/r_accounting.py) | Exit-based R with partial fills, with asserts on fake trades (runnable) |
| [`examples/trailing_ladder.py`](examples/trailing_ladder.py) | Interface stub only — signatures + one-line docstrings, no implementation |
| [`examples/confidence_calibration.py`](examples/confidence_calibration.py) | Interface stub only — signatures + one-line docstrings, no implementation |

`r_accounting.py` is standalone and stdlib-only (`python3 examples/r_accounting.py`).
The other two are published as **interface stubs** — their internals are
intentionally withheld.

## What I'd do differently

- Store R accounting as an **append-only event log** (signal opened, partial
  filled, stop moved, closed) and derive state by folding events, rather than
  mutating a row in place. It makes the atomic-close guarantee fall out naturally
  and makes every historical number reproducible.
- Add a **replay harness** that re-derives all historical outcomes from raw
  price data on every deploy, so a future accounting change can't silently
  rewrite the past without the diff being visible.
- Treat confidence calibration as a **scheduled job with a published reliability
  curve**, not a one-off analysis.

## Disclaimer

For engineering demonstration only. **Not financial advice.** No part of this
repository recommends any trade, asset, or strategy. Signal-service performance
claims — including any this system produced — should be treated with skepticism
unless the accounting is independently reproducible.

## À propos

Ce dépôt documente uniquement l'**architecture logicielle** et la **rigueur de
mesure** d'un système de diffusion de signaux — aucun code source réel, aucun
paramètre de stratégie, aucun secret n'y figure. Réalisé dans le cadre de mon
travail chez OVA MARCOM (agence marketing digital & Web3) —
[ovamarcom.tech](https://ovamarcom.tech).

*Conçu et maintenu par Abderrahman Ettalhaoui — Partner @ OVA MARCOM · [LinkedIn](https://www.linkedin.com/in/abderrahman-ettalhaoui-2a9891238)*

Contact: contact@ovamarcom.tech · https://ovamarcom.tech

<!-- TODO: screenshot -->
