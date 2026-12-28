"""Run the two reviewed Chapter 7 evaluation cells on a tiny, untrained CPU model."""

import argparse
import csv
import hashlib
import itertools
import math
import os
import re
import subprocess
import sys
from pathlib import Path

# Only these exact, reviewed files can supply executable cells. No moving branches.
BASE = (
    "huggingface",
    "8b893f0ede6c781045692a7f892f25a0c92b4805",
    "0629c74f9afcd01239e32c446769c59af3038e8652a83bc68c0e260ff4ec84f4",
)
PATCH = (
    "RahmatullohToirov",
    "a0d20a9d703e09a1c46172dd1ced63b9f3aeb334",
    "30dadfdf7219ce4279ce07eb5d0aaf41a6684a11e3ce949efd260e1edd71a0ad",
)
NAMES = "ABCDE"
TOL = 1e-6


def cells(folder, revision, download=False):
    owner, sha, digest = revision
    path = folder / (sha + ".mdx")
    if download and not path.exists():
        url = f"https://raw.githubusercontent.com/{owner}/course/{sha}/chapters/en/chapter7/6.mdx"
        raw = subprocess.check_output(["curl", "-fsSL", "--retry", "2", url])
    else:
        raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected lesson content for {sha}")
    if not path.exists():
        path.write_bytes(raw)
    blocks = re.findall(r"^```py\n(.*?)\n```", raw.decode(), re.M | re.S)

    def find(marker):
        [block] = (b for b in blocks if marker in b)
        return compile(block, f"{sha}/6.mdx/{marker}", "exec")

    return find


def worker(folder):
    import accelerate
    import torch
    import transformers
    from torch.utils.data import DataLoader
    from transformers import GPT2Config, GPT2LMHeadModel

    base, patch = (cells(folder, rev) for rev in (BASE, PATCH))
    torch.set_num_threads(1)
    torch.manual_seed(41)
    config = GPT2Config(
        n_layer=1, n_head=2, n_embd=16, n_positions=128, vocab_size=32, use_cache=False
    )
    model = GPT2LMHeadModel(config)
    x = torch.randint(0, 32, (5, 128))
    x[-1] = 0  # A deliberately distinct sequence makes repeated examples visible.

    def loader(xs):
        return DataLoader(
            [{"input_ids": row, "id": i} for i, row in enumerate(xs)], batch_size=2
        )

    ctx = dict(
        model=model,
        optimizer=torch.optim.AdamW(model.parameters()),
        eval_dataloader=loader(x),
        train_dataloader=loader(x),
    )
    # Both loops share the proposed CPU-compatible setup. No optimizer steps.
    exec(patch("from accelerate import Accelerator"), ctx)
    acc = ctx["accelerator"]
    world = acc.num_processes
    assert acc.device.type == "cpu" and world in (1, 2)
    acc.print(
        f"CPU processes={world} torch={torch.__version__} transformers={transformers.__version__} accelerate={accelerate.__version__}"
    )
    exec(patch("def keytoken_weighted_loss("), ctx)
    exec(patch("def evaluate():"), ctx)
    old = dict(ctx)
    exec(base("def evaluate():"), old)
    raw = acc.unwrap_model(ctx["model"])
    raw.eval()
    with torch.no_grad():
        output = raw(x, labels=x)
        reference = output.loss.item()
        losses = torch.stack([raw(seq[None], labels=seq[None]).loss for seq in x])
        torch.testing.assert_close(ctx["loss_per_sample"](x, output.logits), losses)
        weights = 1 + ((x == 0) | (x == 2)).sum(1)
        torch.testing.assert_close(
            ctx["keytoken_weighted_loss"](x, output.logits, [0, 2]),
            (weights * losses).mean(),
        )

    def measure(xs):
        # Observe actual indices independently of either loss calculation.
        dl = acc.prepare(loader(xs))
        padded, kept = [], []
        for batch in dl:
            padded.extend(acc.gather(batch["id"]).tolist())
            kept.extend(acc.gather_for_metrics(batch["id"]).tolist())
        assert kept == list(range(len(xs)))
        ctx["eval_dataloader"] = old["eval_dataloader"] = dl
        fixed, ppl = ctx["evaluate"]()
        assert math.isclose(ppl, math.exp(fixed), rel_tol=TOL)
        if world == 1:
            try:
                old["evaluate"]()
            except RuntimeError as error:
                if "zero-dimensional tensor" not in str(error):
                    raise
            else:
                raise AssertionError("Expected the original scalar concatenation error")
            return padded, "scalar_error", fixed
        original, _ = old["evaluate"]()
        return padded, original, fixed

    records = []
    for order in itertools.permutations(range(5)):
        ids, original, fixed = measure(x[list(order)])
        assert abs(fixed - reference) <= TOL
        examples = "".join(NAMES[i] for i in order)
        processed = "".join(examples[i] for i in ids)
        if world == 2:
            prediction = sum(losses[order[i]].item() for i in ids) / len(ids)
            assert abs(prediction - original) <= TOL
        records.append((examples, processed, original, fixed, reference))

    # A full distributed batch should yield no gap. A one-row input stresses padding.
    for control in (x[:4], x[-1:]):
        ids, original, fixed = measure(control)
        with torch.no_grad():
            expected = raw(control, labels=control).loss.item()
        assert abs(fixed - expected) <= TOL
        if world == 2:
            assert abs(original - expected) <= TOL
        acc.print(
            f"Control n={len(control)} observed={ids} reference={expected:.7f} fixed={fixed:.7f}"
        )

    if acc.is_main_process:
        if world == 1:
            with (folder / "sequences.csv").open("w", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(["sequence", "loss"])
                writer.writerows(zip(NAMES, losses.tolist(), strict=True))
        with (folder / f"cpu-{world}.csv").open("w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["order", "observed", "original", "proposed", "reference"])
            writer.writerows(records)
        print(f"{len(records)} orders. First row: {records[0]}")
        if world == 2:
            print(
                "Original range", min(r[2] for r in records), max(r[2] for r in records)
            )
        print(
            "Max absolute error after change",
            max(abs(r[3] - reference) for r in records),
        )
    acc.end_training()


def run(folder):
    if not __debug__:
        raise RuntimeError("Run without -O so numerical checks are enabled.")
    folder.mkdir(exist_ok=True, parents=True)
    for revision in (BASE, PATCH):
        cells(folder, revision, download=True)
    env = dict(
        os.environ, HF_HUB_OFFLINE="1", ACCELERATE_USE_CPU="true", OMP_NUM_THREADS="1"
    )
    env.setdefault("GLOO_SOCKET_IFNAME", "lo0" if sys.platform == "darwin" else "lo")
    args = [str(Path(__file__).resolve()), "--worker", "--output", str(folder)]
    subprocess.run([sys.executable, *args], env=env, check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "torch.distributed.run",
            "--nproc-per-node=2",
            "--master-addr=127.0.0.1",
            "--master-port=29726",
            *args,
        ],
        env=env,
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".work/loss"))
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    (worker if args.worker else run)(args.output)
