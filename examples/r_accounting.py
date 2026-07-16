"""Exit-based R accounting with partial fills.

Standalone, stdlib-only demonstration of the *correct* way to account for a
trading signal's outcome in risk units (R). The point of this file is the
accounting model, not the trades — every number below is fake sample data.

Key ideas (see ../docs/honest-r-accounting.md):
  * R = (exit - entry) / (entry - stop)   for a long spot position.
  * A target contributes R only when a *fill* happens at it (exit-based),
    never because price merely touched it (high-water-mark fallacy).
  * Partial fills are fraction-weighted; the remaining fraction is resolved at
    the final (possibly trailed) stop.

Disclaimer: engineering demonstration only. Not financial advice.

Run:  python3 r_accounting.py
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Fill:
    """A partial close of the position at a given price."""
    price: float
    fraction: float  # portion of the original position closed here, in [0, 1]


@dataclass
class Trade:
    entry: float
    stop: float                      # ORIGINAL stop — defines the risk unit (R)
    fills: list[Fill] = field(default_factory=list)
    remainder_exit: float | None = None  # where the unfilled remainder closes;
    #                                      defaults to `stop`. A trailed stop sets
    #                                      this (e.g. breakeven) WITHOUT changing R.

    def risk_per_unit(self) -> float:
        # R is always sized off the ORIGINAL stop, so a trailed stop can never
        # rescale historical R. See ../docs/honest-r-accounting.md.
        r = self.entry - self.stop
        if r <= 0:
            raise ValueError("stop must be below entry for a long; risk must be positive")
        return r

    def filled_fraction(self) -> float:
        return sum(f.fraction for f in self.fills)

    def realized_r(self) -> float:
        """Fraction-weighted realized R.

        Contributions come ONLY from actual fills plus the remainder resolved at
        the (possibly trailed) exit. Touching a target without a fill contributes
        nothing.
        """
        risk = self.risk_per_unit()
        filled = self.filled_fraction()
        if filled > 1.0 + 1e-9:
            raise ValueError(f"fills exceed position size: {filled:.4f}")

        realized = sum(f.fraction * ((f.price - self.entry) / risk) for f in self.fills)
        remaining = 1.0 - filled
        if remaining > 1e-9:
            exit_price = self.stop if self.remainder_exit is None else self.remainder_exit
            realized += remaining * ((exit_price - self.entry) / risk)
        return realized


def demo() -> None:
    # --- Case A: clean full win at a single target -------------------------
    # Entry 100, stop 95 => risk 5. Full close at 110 => +2R.
    a = Trade(entry=100.0, stop=95.0, fills=[Fill(price=110.0, fraction=1.0)])
    assert abs(a.realized_r() - 2.0) < 1e-9, a.realized_r()

    # --- Case B: partial win then stop out --------------------------------
    # 50% closed at TP (110 => +2R), remaining 50% stopped at 95 (-1R).
    # realized = 0.5*2 + 0.5*(-1) = 0.5R
    b = Trade(entry=100.0, stop=95.0, fills=[Fill(price=110.0, fraction=0.5)])
    assert abs(b.realized_r() - 0.5) < 1e-9, b.realized_r()

    # --- Case C: ladder of partials, remainder trailed to breakeven -------
    # 25% @ 105 (+1R), 25% @ 110 (+2R), 25% @ 115 (+3R); stop trailed to entry
    # (100) so the last 25% closes at 0R.
    c = Trade(
        entry=100.0,
        stop=95.0,             # original stop => risk 5 (defines R)
        remainder_exit=100.0,  # stop trailed to breakeven for the last 25%
        fills=[Fill(105.0, 0.25), Fill(110.0, 0.25), Fill(115.0, 0.25)],
    )
    # R sized off original risk (5): +1R, +2R, +3R, and 0R at trailed breakeven.
    expected_c = 0.25 * 1 + 0.25 * 2 + 0.25 * 3 + 0.25 * 0
    assert abs(c.realized_r() - expected_c) < 1e-9, c.realized_r()

    # --- Case D: the high-water-mark fallacy, made explicit ---------------
    # Price wicked to 115 but NOTHING closed there. The only fill is the stop.
    # Honest accounting books -1R. A high-water-mark bug would book ~+3R.
    d = Trade(entry=100.0, stop=95.0, fills=[])  # no partials; remainder at stop
    assert abs(d.realized_r() - (-1.0)) < 1e-9, d.realized_r()

    print("r_accounting demo — all cases:")
    for name, t in {"A full win": a, "B partial": b, "C ladder": c, "D stopped": d}.items():
        print(f"  {name:<12} realized = {t.realized_r():+.3f} R "
              f"(filled {t.filled_fraction()*100:.0f}%)")
    print("all asserts passed.")


if __name__ == "__main__":
    demo()
