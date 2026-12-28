"""Check the actual Chapter 7.3 evaluation block, on a small CPU fixture."""

import math
import textwrap

import torch
from accelerate import Accelerator
from sources import GITHUB, verified_text
from torch.utils.data import DataLoader
from transformers import DistilBertConfig, DistilBertForMaskedLM

LESSON = "chapters/en/chapter7/3.mdx"
ORIGINAL = "8b893f0ede6c781045692a7f892f25a0c92b4805"
PROPOSED = "b6eb47b2f0e0ec189d754e824da9f433d1462475"


def block(owner, revision, digest):
    text = verified_text(
        f"{revision}.mdx", f"{GITHUB}/{owner}/course/{revision}/{LESSON}", digest
    )
    _, loop = text.split("    # Evaluation\n    model.eval()\n")
    assert "    # Save and upload" in loop
    code = "model.eval()\n" + textwrap.dedent(loop.split('    print(f">>> Epoch')[0])
    return compile(code, LESSON, "exec")


torch.set_num_threads(1)
accelerator = Accelerator(cpu=True)
with accelerator.main_process_first():
    base = block(
        "huggingface",
        ORIGINAL,
        "3d1d5fa7306e865b58565b3cda03b99d1ce45db4a595ac2c4f38368aa632743f",
    )
    patch = block(
        "RahmatullohToirov",
        PROPOSED,
        "196297f2db9f5d0d281a8899109ed3836a92890036e9051c4525632fcc57cf8e",
    )
torch.manual_seed(41)
model = DistilBertForMaskedLM(
    DistilBertConfig(
        vocab_size=32,
        dim=16,
        hidden_dim=32,
        n_heads=2,
        n_layers=1,
        max_position_embeddings=16,
    )
).eval()
tokens = torch.randint(2, 32, (5, 8))
model = accelerator.prepare(model)


def fixtures(counts):
    selected = torch.arange(8)[None, :] < torch.tensor(counts)[:, None]
    ids = tokens.masked_fill(selected, 1)
    labels = tokens.masked_fill(~selected, -100)
    with torch.no_grad():
        expected = math.exp(
            accelerator.unwrap_model(model)(input_ids=ids, labels=labels).loss.item()
        )
    dataset = [{"input_ids": x, "labels": y} for x, y in zip(ids, labels)]
    return dataset, expected


def compute(code, dataset, size):
    dl = accelerator.prepare(DataLoader(dataset, batch_size=size))
    ctx = dict(
        torch=torch,
        math=math,
        model=model,
        accelerator=accelerator,
        eval_dataloader=dl,
        eval_dataset=dataset,
        batch_size=size,
    )
    exec(code, ctx)
    return ctx["perplexity"]


assert accelerator.num_processes in (1, 2)
accelerator.print(f"processes={accelerator.num_processes}")
for counts in ([1, 2, 4, 3, 6], [2] * 5, [0, 0, 2, 1, 3]):
    dataset, expected = fixtures(counts)
    accelerator.print(f"targets={counts}, full-batch reference={expected:.8f}")
    for size in (1, 2, 3, 5):
        before = compute(base, dataset, size)
        after = compute(patch, dataset, size)
        assert math.isclose(after, expected, rel_tol=1e-6), (size, after, expected)
        accelerator.print(f"bs={size} original={before:.8f} proposed={after:.8f}")
        if size == 2 and counts[0] == 1:
            assert abs(before - expected) > 0.001
        if size == 2 and counts[0] == 0:
            assert math.isnan(before)

dataset, _ = fixtures([0] * 5)
try:
    compute(patch, dataset, 2)
except ValueError as error:
    assert "masked" in str(error)
    accelerator.print("No masked targets: clear error")
else:
    raise AssertionError("Expected an explicit error for all ignored targets")
accelerator.end_training()
