"""Trailing-stop ladder — interface stub.

This file publishes the *interface* of a trailing-stop ladder only: type
signatures and one-line docstrings. The working internals (the ratchet logic,
the stop-out rules, the demo/asserts) are intentionally withheld from this
public showcase.

Disclaimer: engineering demonstration only. Not financial advice.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Rung:
    """One rung of the ladder: a target, the fraction to close, and the new stop."""
    target: float
    close_fraction: float
    new_stop: float


@dataclass
class LadderState:
    """State of a position moving through a trailing-stop ladder."""
    entry: float
    stop: float
    rungs: list[Rung]

    def risk_per_unit(self) -> float:
        """Risk unit (R) implied by entry and the original stop."""
        raise NotImplementedError("interface stub — implementation withheld")

    def step(self, price: float) -> None:
        """Advance the ladder by one price observation."""
        raise NotImplementedError("interface stub — implementation withheld")

    @property
    def is_closed(self) -> bool:
        """True once the whole position has been closed."""
        raise NotImplementedError("interface stub — implementation withheld")
