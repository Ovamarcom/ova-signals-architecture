"""Trailing-stop ladder as a state machine.

Standalone, stdlib-only demonstration of a trailing-stop ladder: as price
advances through a series of target rungs, a fraction of the position is closed
and the stop is ratcheted upward. The stop only ever moves up (for a long),
never down.

Every price series below is fake sample data. The point is the state machine.

Disclaimer: engineering demonstration only. Not financial advice.

Run:  python3 trailing_ladder.py
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Rung:
    target: float        # price at which this rung triggers
    close_fraction: float  # fraction of original position to close here
    new_stop: float      # stop is ratcheted to this level once the rung triggers


@dataclass
class LadderState:
    entry: float
    stop: float
    rungs: list[Rung]
    triggered: list[int] = field(default_factory=list)  # indices of fired rungs
    closed_fraction: float = 0.0
    events: list[str] = field(default_factory=list)

    def risk_per_unit(self) -> float:
        return self.entry - self.stop  # note: uses the ORIGINAL stop for R sizing

    def step(self, price: float) -> None:
        """Feed one price observation to the ladder."""
        # 1) Ratchet through any rungs the price has reached, in order.
        for i, rung in enumerate(self.rungs):
            if i in self.triggered:
                continue
            if price >= rung.target:
                self.triggered.append(i)
                self.closed_fraction += rung.close_fraction
                # Stop only moves up.
                if rung.new_stop > self.stop:
                    self.stop = rung.new_stop
                self.events.append(
                    f"price {price:.2f} >= TP{i+1} {rung.target:.2f}: "
                    f"closed {rung.close_fraction*100:.0f}%, stop -> {self.stop:.2f}"
                )

        # 2) Stop-out check for the remaining size.
        if self.closed_fraction < 1.0 - 1e-9 and price <= self.stop:
            remaining = 1.0 - self.closed_fraction
            self.events.append(
                f"price {price:.2f} <= stop {self.stop:.2f}: "
                f"closed remaining {remaining*100:.0f}%"
            )
            self.closed_fraction = 1.0

    @property
    def is_closed(self) -> bool:
        return self.closed_fraction >= 1.0 - 1e-9


def demo() -> None:
    # Entry 100, initial stop 96 (risk 4). Four TP rungs; stop ratchets up.
    ladder = LadderState(
        entry=100.0,
        stop=96.0,
        rungs=[
            Rung(target=104.0, close_fraction=0.25, new_stop=100.0),  # TP1 -> breakeven
            Rung(target=108.0, close_fraction=0.25, new_stop=104.0),  # TP2 -> lock TP1
            Rung(target=112.0, close_fraction=0.25, new_stop=108.0),  # TP3 -> lock TP2
            Rung(target=116.0, close_fraction=0.25, new_stop=112.0),  # TP4 -> lock TP3
        ],
    )

    # Fake price path: climbs through TP1..TP3, then reverses into the trailed stop.
    price_series = [100, 101, 104, 106, 108, 110, 112, 111, 109, 108]

    print("trailing_ladder demo")
    print(f"  entry={ladder.entry} initial_stop={ladder.stop} "
          f"risk_per_unit={ladder.risk_per_unit():.2f}")
    for p in price_series:
        ladder.step(float(p))
        if ladder.is_closed:
            break

    for e in ladder.events:
        print("   -", e)

    assert ladder.is_closed, "ladder should have fully closed on the reversal"
    # TP1..TP3 fired (75%), remainder closed when price fell to the trailed stop (108).
    assert set(ladder.triggered) == {0, 1, 2}, ladder.triggered
    print("  final stop:", ladder.stop, "| fully closed:", ladder.is_closed)
    print("all asserts passed.")


if __name__ == "__main__":
    demo()
