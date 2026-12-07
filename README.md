# ova-signals-architecture

[![test](https://github.com/Ovamarcom/ova-signals-architecture/actions/workflows/test.yml/badge.svg)](https://github.com/Ovamarcom/ova-signals-architecture/actions/workflows/test.yml)

Architecture notes and standalone code examples for a Telegram crypto-signal
**delivery and measurement system**, and the public experiment that runs on it:
the [@ovasignal](https://t.me/ovasignal) channel. This repository documents
*engineering patterns*: message formatting, R accounting, trailing-stop state
machines and honest measurement. **It contains none of the real source code,
thresholds or configuration.** Every example here is written from scratch and
runs on embedded fake data.

> **Disclaimer**: This repository and the @ovasignal channel are an engineering
> and transparency experiment. Nothing here is financial advice or a
> recommendation to buy or sell anything. Trading crypto carries a high risk of
> loss, and nothing in this project promises or implies profit. Every card on
> the channel carries the same disclaimer.

---

## What

A live system that reads signal messages from source Telegram channels, turns
them into a standard card, publishes the card to the public @ovasignal channel
and tracks every outcome against market prices. What it does:

- Reads source messages as they arrive and parses them into structured signals.
- Uses an AI model **only as a parser**. It extracts the pair, entry zone, targets
  and stop from the source message. It does not pick trades or invent levels.
- Uses the targets and stop **from the source message** (native levels, any
  number of targets). The system does not set its own.
- Removes duplicates before publishing.
- Formats and posts a bilingual card with a disclaimer.
- Tracks open signals against exchange prices and posts updates when targets or
  stops are hit.
- Can move the stop to break-even after the first target (trailing rule).
- Closes every trade through one atomic path, so a trade is counted exactly once.

This repo explains **how** those pieces are engineered and, more importantly,
**how outcomes are measured honestly**, which is where most public signal
channels quietly fall apart.

## The experiment

@ovasignal is run as an open, evolving public experiment. The aim is to find
out, in public and with honest accounting, whether a signal channel can improve
step by step toward respectable win rates. That is a goal, not a promise.

- **Every published signal counts.** A trade enters the sample when it is
  published and never leaves. Open and losing trades stay in. See the
  sample-validity rules in
  [`docs/honest-r-accounting.md`](docs/honest-r-accounting.md).
- **Results are not guaranteed.** Past and current results may be poor, and the
  system has not been shown to have an edge. If that stays true, the experiment
  says so and changes or stops.
- **The system changes in the open.** Entry rules, filters, exits and the
  parser are changed one at a time and recorded, so each change can be judged
  against the same measurement rules.
- **Subscribers have a say.** The audience can vote on whether the channel
  continues.

Treat the channel as a test, not as advice or a source of income.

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
    A[Source channels] --> B[Listener]
    B --> C[AI parser]
    C --> D[Dedup]
    D --> E[Publisher]
    E --> F[(Tracking DB)]
    G[Exchange prices] --> H[Tracker]
    F --> H
    H -->|updates and outcomes| E
    H --> I[R accounting]
```

- **Source channels and listener**: the incoming messages the system reads.
- **AI parser**: turns free text into a structured signal (pair, entry, targets,
  stop). Parsing only, no trade selection.
- **Dedup**: drops repeats of the same signal.
- **Publisher**: renders the bilingual card with disclaimer and posts it.
- **Tracking DB**: durable record of every signal and its outcome.
- **Tracker**: checks exchange prices, posts updates and closes trades atomically.
- **R accounting**: normalizes everything into **R** (risk units) and is the
  single source of truth for outcome math.

## Key engineering decisions

- **Everything is denominated in R.** Absolute prices are for display; all
  performance math uses risk units so results are comparable across assets and
  position sizes. See [`examples/r_accounting.py`](examples/r_accounting.py).
- **Exit-based accounting, never high-water-mark.** A trade's result is what you
  could actually realize at the exit, given the fills that occurred — *not* the
  most favorable target the price ever brushed.
- **Partial fills are first-class.** Each target can close a fraction of the
  position; the realized R is the weighted sum of the closed fractions plus
  whatever remains at the final stop or trailing stop.
- **The close path is atomic.** A trade transitions to a closed state exactly
  once. No double-credit, no half-closed limbo if the process restarts.
- **Confidence is checked, not asserted.** Any score attached to a signal is
  compared with realized outcomes rather than taken at face value. The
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

For engineering and transparency purposes only. **Not financial advice.** No part
of this repository or the @ovasignal channel recommends any trade, asset or
strategy. Performance claims of any signal service, including this one, should be
treated with skepticism unless the accounting is independently reproducible.

## À propos

Ce dépôt documente uniquement l'**architecture logicielle** et la **rigueur de
mesure** d'un système de diffusion de signaux — aucun code source réel, aucun
paramètre de stratégie, aucun secret n'y figure. Réalisé dans le cadre de mon
travail chez OVA MARCOM (agence marketing digital & Web3) —
[ovamarcom.tech](https://ovamarcom.tech).

*Conçu et maintenu par Abderrahman Ettalhaoui — Partner @ OVA MARCOM · [LinkedIn](https://www.linkedin.com/in/abderrahman-ettalhaoui-2a9891238)*

Contact: contact@ovamarcom.tech · https://ovamarcom.tech

<!-- TODO: screenshot -->
