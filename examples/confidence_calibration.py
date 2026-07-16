"""Confidence calibration against realized outcomes.

Standalone, stdlib-only demonstration of how to check whether a confidence
score is *calibrated*: among all signals tagged "70% confident", roughly 70%
should resolve favorably. If they don't, the score is decorative.

We bucket predictions by confidence, compare each bucket's predicted rate to its
observed hit rate, and report a simple Expected Calibration Error (ECE).

Every prediction/outcome pair below is fake sample data.

Disclaimer: engineering demonstration only. Not financial advice.

Run:  python3 confidence_calibration.py
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Record:
    confidence: float  # predicted probability of a favorable resolution, in [0, 1]
    hit: bool          # did it resolve favorably?


def bucketize(records: list[Record], n_bins: int = 5) -> list[dict]:
    """Group records into equal-width confidence bins and summarize each."""
    bins: list[dict] = []
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        in_bin = [
            r for r in records
            if (lo <= r.confidence < hi) or (b == n_bins - 1 and r.confidence == hi)
        ]
        if not in_bin:
            bins.append({"lo": lo, "hi": hi, "n": 0, "pred": 0.0, "obs": 0.0})
            continue
        pred = sum(r.confidence for r in in_bin) / len(in_bin)
        obs = sum(1 for r in in_bin if r.hit) / len(in_bin)
        bins.append({"lo": lo, "hi": hi, "n": len(in_bin), "pred": pred, "obs": obs})
    return bins


def expected_calibration_error(records: list[Record], n_bins: int = 5) -> float:
    """Weighted mean gap between predicted confidence and observed hit rate."""
    total = len(records)
    ece = 0.0
    for bucket in bucketize(records, n_bins):
        if bucket["n"] == 0:
            continue
        ece += (bucket["n"] / total) * abs(bucket["pred"] - bucket["obs"])
    return ece


def _make_fake_data() -> list[Record]:
    """Deterministic fake dataset: a WELL-calibrated cohort plus one badly
    overconfident bucket, so the ECE is clearly non-zero and explainable."""
    records: list[Record] = []
    # Well-calibrated buckets: hit pattern matches the confidence rate.
    # 0.30 -> 3/10 hit, 0.50 -> 5/10, 0.70 -> 7/10, 0.90 -> 9/10.
    for conf, hits in [(0.30, 3), (0.50, 5), (0.70, 7), (0.90, 9)]:
        records += [Record(conf, i < hits) for i in range(10)]
    # An overconfident bucket: tagged 0.90 but only 4/10 actually resolve well.
    records += [Record(0.90, i < 4) for i in range(10)]
    return records


def demo() -> None:
    records = _make_fake_data()
    print("confidence_calibration demo")
    print(f"  {'bin':<12}{'n':>4}{'pred':>8}{'obs':>8}{'gap':>8}")
    for bucket in bucketize(records, n_bins=5):
        if bucket["n"] == 0:
            continue
        gap = bucket["pred"] - bucket["obs"]
        print(f"  [{bucket['lo']:.1f},{bucket['hi']:.1f})"
              f"{bucket['n']:>5}{bucket['pred']:>8.2f}{bucket['obs']:>8.2f}{gap:>+8.2f}")

    ece = expected_calibration_error(records, n_bins=5)
    print(f"  Expected Calibration Error = {ece:.3f}")

    # The 0.30/0.50/0.70 buckets are perfectly calibrated; the 0.90 bin mixes a
    # calibrated cohort (9/10) with an overconfident one (4/10), so it drags the
    # top bucket's observed rate down and ECE is clearly positive.
    assert ece > 0.05, f"expected visible miscalibration, got ECE={ece}"
    # Sanity: a perfectly calibrated dataset has ECE ~ 0.
    perfect = [Record(0.30, i < 3) for i in range(10)] + \
              [Record(0.70, i < 7) for i in range(10)]
    assert expected_calibration_error(perfect, 5) < 1e-9
    print("all asserts passed.")


if __name__ == "__main__":
    demo()
