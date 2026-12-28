"""Reproduce the state mismatch in TorchEval #252 and validate weighted AUROC."""

import argparse
from hashlib import sha256
from pathlib import Path

import torch
from sklearn.metrics import roc_auc_score
from torcheval.metrics.classification import auroc

BASE = "3ee7f59c33880a62aeb3ae4182a6151ce8b471562eaff8e20846def64ee4e0c8"
PROPOSAL = "b65453905fb684263761d52a5697bc2bac463f89ac7c64741225de81d1a9bfa4"


def check_source(baseline):
    root = Path(auroc.__file__).resolve().parents[1]
    digests = {
        "classification/auroc.py": BASE if baseline else PROPOSAL,
        "functional/classification/auroc.py": "527d74776abf682d84ba6e4db202591d5e1823bf37fb4bbfdffcf7f2d7b082af",
        "metric.py": "677bc55b3c2906a3a93085c478c0899b9c36a049d558b27ccead42ecc097d55b",
    }
    for name, expected in digests.items():
        if sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected TorchEval source at {root / name}")


def check_placement(baseline):
    # The meta device has no storage. It can check placement but cannot score.
    metric = auroc.BinaryAUROC(device=torch.device("meta"))
    weights = torch.tensor([2.0, 1.0])
    metric.update(torch.tensor([0.1, 0.9]), torch.tensor([0, 1]), weights)
    states = (metric.inputs, metric.targets, metric.weights)
    devices = tuple(state[0].device.type for state in states)
    expected = ("meta", "meta", "cpu" if baseline else "meta")
    if devices != expected or metric.weights[0].dtype != weights.dtype:
        raise AssertionError((devices, expected, metric.weights[0].dtype))
    print("Predictions, labels, weights:", *devices)


def example(device):
    x = torch.tensor([0.1, 0.4, 0.35, 0.8], device=device)
    y = torch.tensor([0, 0, 1, 1], device=device)
    w = torch.tensor([1.0, 3.0, 1.0, 1.0], device=device)
    for weights, expected in [(w, 0.625), (None, 0.75)]:
        result = auroc.BinaryAUROC().update(x, y, weights).compute().item()
        if result != expected:
            raise AssertionError((result, expected))
    print("Four examples: 0.625 weighted, 0.75 unweighted")


def pair_count(x, y, w):
    """Each tied positive-negative pair gets half its weight."""
    positive, negative = y == 1, y == 0
    diff = x[positive, None] - x[negative]
    pairs = w[positive, None].double() * w[negative].double()
    return float((pairs * ((diff > 0) + 0.5 * (diff == 0))).sum() / pairs.sum())


def run(seed, tasks, mode, device):
    rng = torch.Generator().manual_seed(seed)
    scores = torch.randint(0, 6, (tasks, 32), generator=rng).float() / 5
    labels = torch.randint(0, 2, (tasks, 32), generator=rng)
    labels[:, 0], labels[:, 1] = 0, 1
    weights = torch.randint(1, 6, (tasks, 32), generator=rng).float()
    if mode == "mixed":
        weights[:, 8:16] = 1
    if mode == "default":
        weights.fill_(1)
    expected = torch.tensor(
        [pair_count(x, y, w) for x, y, w in zip(scores, labels, weights)],
        dtype=torch.double,
    )
    oracle = torch.tensor(
        [
            roc_auc_score(y, x, sample_weight=w)
            for x, y, w in zip(scores, labels, weights)
        ],
        dtype=torch.double,
    )
    torch.testing.assert_close(oracle, expected, rtol=1e-12, atol=1e-12)
    chunks = []
    metric = auroc.BinaryAUROC(num_tasks=tasks)
    for i in range(4):
        source = device if i % 2 == 0 else "cpu"
        x, y, w = (
            v[:, 8 * i : 8 * (i + 1)].squeeze(0).to(source)
            for v in (scores, labels, weights)
        )
        if mode == "default" or (mode == "mixed" and i == 1):
            w = None
        metric.update(x, y, w)
        chunks.append(auroc.BinaryAUROC(num_tasks=tasks).update(x, y, w))
    merged = auroc.BinaryAUROC(num_tasks=tasks).merge_state(chunks)
    for result in (metric.compute(), merged.compute()):
        torch.testing.assert_close(result.reshape(-1), expected, rtol=1e-7, atol=1e-8)
    return 2 * tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline", action="store_true", help="Check the original state mismatch only"
    )
    parser.add_argument("--device", choices=("cpu", "mps", "cuda"), default="cpu")
    args = parser.parse_args()
    check_source(args.baseline)
    check_placement(args.baseline)
    if args.baseline:
        return
    example(args.device)
    checks = sum(
        run(seed, n, mode, args.device)
        for seed in range(20)
        for n in (1, 3)
        for mode in ("weighted", "mixed", "default")
    )
    print(
        f"Input batches alternate between {args.device} and cpu"
        if args.device != "cpu"
        else "CPU batches only"
    )
    print(f"{checks} scores matched pair counts and scikit-learn")


if __name__ == "__main__":
    main()
