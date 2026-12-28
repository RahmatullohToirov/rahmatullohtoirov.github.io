"""Validate and time the reciprocal rank suggestion on TorchMetrics PR 3808."""

import itertools
import math
import statistics
import timeit
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import torch
import torchmetrics.functional.retrieval.reciprocal_rank as rr

SOURCE = {
    "_ties.py": "32a6956d670b0f61879020206b01ae89f91256c646dba015b9697c027fb0f642",
    "reciprocal_rank.py": "6574f1e3a5c56cddd14aa1985eaea31b84b1b206bb12b8a519e6194c84aeaed4",
}


def linear(counts, relevant, k):
    start = 0
    for size, hits in zip(counts.tolist(), relevant.tolist()):
        if start >= k:
            break
        hits = int(hits)
        if not hits:
            start += size
            continue
        # The first relevant item must occur in this group, possibly beyond k.
        expected = 0.0
        miss = 1.0
        for offset in range(min(size - hits + 1, k - start)):
            p = hits / (size - offset)
            expected += miss * p / (start + offset + 1)
            miss *= 1.0 - p
        return expected
    return 0.0


def verify():
    """Enumerate all placements of hits in one or two groups through length 8."""
    cases = 0
    for n in range(1, 9):
        for split in range(1, n + 1):
            sizes = [split, n - split] if split < n else [n]
            for hits in itertools.product(*(range(s + 1) for s in sizes)):
                # Each placement occurs equally often in a random tie permutation.
                positions = [
                    itertools.combinations(range(start + 1, start + size + 1), h)
                    for start, size, h in zip((0, split), sizes, hits)
                ]
                first = [
                    min(sum(groups, ()), default=n + 1)
                    for groups in itertools.product(*positions)
                ]
                for k in range(1, n + 1):
                    reference = statistics.fmean(
                        1 / r if r <= k else 0.0 for r in first
                    )
                    for fn in (rr._expected_reciprocal_rank, linear):
                        value = fn(torch.tensor(sizes), torch.tensor(hits).float(), k)
                        if not math.isclose(value, reference, rel_tol=0, abs_tol=1e-12):
                            raise AssertionError((fn, sizes, hits, k, value, reference))
                    cases += 1
    print(f"{cases:,} cases matched exhaustive enumeration for both implementations")


def timings(n):
    preds = torch.ones(n)
    target = torch.zeros(n, dtype=torch.long)
    target[0] = 1
    reference = math.fsum(1 / i for i in range(1, n + 1)) / n

    def call():
        return rr.retrieval_reciprocal_rank(preds, target).item()

    times = []
    for fn in (rr._expected_reciprocal_rank, linear):
        with patch.object(rr, "_expected_reciprocal_rank", fn):
            if not math.isclose(call(), reference, rel_tol=1e-6):
                raise AssertionError((fn, n, reference))
            samples = timeit.repeat(call, number=1, repeat=7)
            times.append(statistics.median(samples) * 1000)
    return times


if __name__ == "__main__":
    for name, digest in SOURCE.items():
        path = Path(rr.__file__).with_name(name)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Expected TorchMetrics 4ceac84 at {path}")
    torch.set_num_threads(1)
    verify()
    print("Documents   PR (ms)   Suggestion (ms)")
    for n in (512, 1024, 2048, 4096):
        before, after = timings(n)
        print(f"{n:9}   {before:7.3f}   {after:15.3f}")
