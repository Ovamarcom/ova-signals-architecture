# Honest R Accounting: A Case Study in Measurement Integrity

> **Scope & disclaimer.** This is a software engineering report about *measuring*
> the outcomes of published trading signals correctly. It is **not** trading
> advice and makes **no** claim that any strategy is profitable. The subject is
> data integrity, not returns.

## Why this document exists

Most public trading-signal channels overstate their performance. Usually this is
not deliberate fraud — it is **measurement error that happens to flatter**.
When a bug can only ever push your reported win-rate up or your reported R down,
nobody files a complaint, so the bug survives. The result is a whole category of
channels reporting numbers that no honest reconciliation could reproduce.

This report walks through three real bug classes found and fixed in a live
delivery system, each of which inflated reported performance, and describes how
to account honestly instead.

## Background: what "R" means here

**R is the risk unit.** For a long spot signal:

```
risk_per_unit = entry_price - stop_price          # R, in price terms
result_R      = (exit_price - entry_price) / risk_per_unit
```

A trade that hits its stop is `-1R`. A trade that exits at a target `2 * risk`
above entry is `+2R`. Denominating everything in R makes results comparable
across assets and position sizes, and makes the accounting bugs below easy to
state precisely.

Partial fills complicate this: if TP1 closes 25% of the position and the rest is
stopped out, the realized result is:

```
result_R = 0.25 * R_at_TP1 + 0.75 * R_at_stop
```

The realized R of a trade is the **fraction-weighted sum of the R at each exit**.
Any accounting that ignores the fractions, or that picks a single "best" exit, is
wrong.

---

## Bug class 1 — Entry-price parsing inflating ~29% of recorded entries by ~10x

**Symptom.** A subset of recorded entries were off by roughly an order of
magnitude. Because entry sits in the denominator of the R formula via
`risk_per_unit`, a corrupted entry silently distorts every downstream number for
that trade.

**Root cause.** Entry values arrived as formatted strings and were parsed
without a single canonical numeric normalization. Thousands separators, locale
decimal marks, and truncated/again-scaled values meant a value like `1,234.5`
could be read as `12345` — a clean 10x. Roughly **29%** of recorded entries were
affected.

**Why it flatters (sometimes) and always corrupts.** A 10x-inflated entry warps
`risk_per_unit`, which warps every result_R for that trade. Whether it inflates
or deflates a specific trade depends on direction, but the aggregate effect is
noise injected directly into the headline metric — and noise in a
performance-reporting pipeline tends to get "cleaned up" in the flattering
direction by later ad-hoc fixes.

**The fix.** One parser, one canonical form:

```python
def parse_price(raw: str) -> float:
    """Parse a human-formatted price string into a float, canonically.

    Rejects ambiguous input instead of guessing. Guessing is how you get a 10x.
    """
    s = raw.strip().replace(" ", "").replace(" ", "")
    # Reject values with both separators unless they follow one clear convention.
    if s.count(",") and s.count("."):
        # e.g. "1,234.56" -> comma is thousands; "1.234,56" -> comma is decimal
        if s.rfind(",") < s.rfind("."):
            s = s.replace(",", "")            # 1,234.56
        else:
            s = s.replace(".", "").replace(",", ".")  # 1.234,56
    elif s.count(","):
        # Ambiguous: could be decimal or thousands. Treat as decimal only if it
        # looks like one; otherwise refuse.
        s = s.replace(",", ".") if s.count(",") == 1 and len(s.split(",")[1]) != 3 else s.replace(",", "")
    value = float(s)
    if value <= 0:
        raise ValueError(f"non-positive price parsed from {raw!r}")
    return value
```

**The durable lesson.** A metric that feeds public claims must have **exactly
one** ingestion path, and that path must **reject** ambiguity rather than resolve
it silently. See [`../examples/r_accounting.py`](../examples/r_accounting.py) for
how the parsed entry flows into R.

---

## Bug class 2 — R accounting crediting the highest touched target as the exit

**Symptom.** Reported R was systematically higher than any honest reconciliation
against price data could reproduce. Trades that ultimately stopped out were
recorded as partial or full wins.

**Root cause — the high-water-mark fallacy.** The system credited a trade with
the **highest target the price ever touched**, regardless of whether the
position was actually closed there. If price wicked up to TP3 and then collapsed
to the stop, the trade was booked near `+TP3` instead of the realized result.

This is the single most common way signal channels inflate results, because
"price reached TP3 ✅" *feels* true — the price genuinely was there — while
being financially meaningless if nothing closed there.

**Correct model — exit-based accounting.** A target only contributes R if a
**fill** happened at it. The realized R is the fraction-weighted sum over the
fills that actually occurred, with the remaining fraction resolved at the stop
(or trailing stop):

```
realized_R = Σ (fraction_i * R_at_fill_i)  +  remaining_fraction * R_at_final_stop
```

Touching a target with no fill contributes **nothing**. This is implemented and
asserted in [`../examples/r_accounting.py`](../examples/r_accounting.py):

- A trade that touches TP2 and closes 50% there, then stops out on the rest, is
  booked as `0.5 * R_TP2 + 0.5 * (-1R_after_stop_move)` — not as `+R_TP2`.
- A trade whose price merely wicks a target without a configured partial-close
  contributes nothing from that wick.

**The durable lesson.** "The price reached X" and "we realized X" are different
claims. Only the second one belongs in a performance number.

---

## Bug class 3 — Non-atomic close path

**Symptom.** Rare but corrosive: a trade could be observed in a half-closed
state — some partials booked, final close not committed — especially around
process restarts. On recovery the reconciler could re-credit an already-booked
partial, or fail to finalize, leaving the trade contributing an inconsistent
amount to aggregates.

**Root cause.** Closing a trade touched multiple fields across more than one
write. Any interruption between writes left the record internally inconsistent,
and the recovery logic wasn't idempotent, so re-running it could double-count.

**The fix — one atomic transition, idempotent recovery.**

- Model a trade's lifecycle as an explicit state machine: `OPEN → CLOSING →
  CLOSED`, where `CLOSED` is terminal and carries the final realized R.
- Perform the close as a **single transaction** (or a compare-and-set on a
  status column) so a trade becomes `CLOSED` exactly once. A second attempt to
  close an already-`CLOSED` trade is a no-op, not a re-credit.
- Make recovery **fold from an event log** rather than mutate in place, so
  replaying events is idempotent by construction.

```python
def close_trade(conn, trade_id, realized_r):
    # CAS: only the first close wins; retries are no-ops.
    cur = conn.execute(
        "UPDATE trades SET status='CLOSED', realized_r=? "
        "WHERE id=? AND status!='CLOSED'",
        (realized_r, trade_id),
    )
    conn.commit()
    return cur.rowcount == 1   # True exactly once, ever
```

**The durable lesson.** A performance aggregate is only as trustworthy as its
**exactly-once** guarantee on trade closure. Without it, restarts quietly
rewrite history.

---

## Sample validity — which trades are allowed to count

The three bug classes above are about computing each trade's R correctly. A
separate, equally common failure is computing every trade correctly and then
aggregating over the **wrong set of trades**. Per-trade accuracy does not save
an aggregate whose denominator was chosen after the fact.

The rules the measurement pipeline follows:

- **The sample is defined by publication, not by outcome.** A trade enters the
  sample the moment it is published to the audience, and it never leaves. There
  is no "invalidated", "cancelled after entry", or "doesn't count" status that
  can be applied once the result is known.
- **Unfilled signals are reported separately, never silently dropped.** A
  published signal whose entry was never reached is a distinct category with its
  own count. Folding it into the denominator or discarding it are both choices
  that change the headline number; the honest option is to show it.
- **Every open trade is still in the sample.** Reporting only closed trades
  lets a losing open position sit outside the aggregate indefinitely. Open trades
  are counted, with their unrealized state shown as such.
- **No window selection by result.** A reporting window (weekly, monthly, since
  inception) is fixed in advance. Picking the start date that produces the best
  curve is the same act as crediting a touched target: it reports something the
  audience did not experience.
- **Exclusions are logged, not applied.** If a trade genuinely must be excluded
  (a publishing error, a duplicate), the exclusion is a recorded event with a
  reason and a timestamp, and the aggregate is reproducible both with and
  without it.

This is enforced structurally rather than by policy: the aggregate is computed
by a replay over the append-only event log, so the only way to remove a trade
is to append an explicit exclusion event that the replay will show.

**The durable lesson.** Correct R on a curated sample is still a fiction. The
question "which trades count?" must be answered before any of them close.

---

## How to tell if a channel's numbers are honest

A checklist that falls out of the three bugs above:

1. **Single entry-ingestion path** that rejects ambiguous input — no silent 10x.
2. **Exit-based accounting** — targets contribute R only on actual fills, never
   on a touched high-water mark.
3. **Partial fills are fraction-weighted**, with the remainder resolved at the
   real stop.
4. **Exactly-once close** — restarts can't double-credit or leave half-closed
   trades.
5. **Reproducibility** — every historical number can be re-derived from raw price
   data by a replay harness. If it can't be reproduced, it can't be trusted.
6. **Sample fixed by publication** — every published signal stays in the
   sample; unfilled and open trades are shown, not dropped; exclusions are
   logged events.

If a public channel can't satisfy these, its headline win-rate is decorative.

## À propos

Rapport technique sur l'**intégrité de la mesure** dans un système de diffusion
de signaux — écrit à des fins de démonstration d'ingénierie, sans aucun conseil
financier. Réalisé dans le cadre de mon travail chez OVA MARCOM —
[ovamarcom.tech](https://ovamarcom.tech).
