"""Replay the paired cutoff analysis from a frozen public set of retrieval scores."""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from subprocess import run
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    "https://huggingface.co/RahmatullohToirov/uzbek-apostrophe-restorer/resolve/"
    "14590729190f5be2e4c6948b79104ed1012df898/studies/belebele/controls/records/"
)
HASHES = {
    "e5_short.tsv": "4b8549eb6f2f838b6b260caa912f1b7d1401e30cf974d288b2b65aef35926a36",
    "e5_short.trim.tsv": "1e26dcc40470981da4f48eb33c87570dfe92056c15db2c4404c1c48cf162d2fe",
    "mini.tsv": "d3da4f79a23545a5e124c4e919f6824083cb3707d1ae77d99b38b865beb237c8",
    "mini.trim.tsv": "6ce1f55952e6eb61c28ef7fb17d3331c24b72afdf4078b01b274ecd2f03790eb",
}


def ndcg(rank, k=10):
    return 1 / math.log2(1 + rank) if rank <= k else 0.0


def read(source, name):
    path = source / name
    if not path.exists():
        source.mkdir(parents=True, exist_ok=True)
        data = run(
            ["curl", "-fsSL", "--retry", "3", SOURCE + name],
            check=True,
            capture_output=True,
        ).stdout
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError("Unexpected file digest for " + name)
    if not path.exists():
        path.write_bytes(data)

    pairs = {}
    for r in csv.DictReader(io.StringIO(data.decode()), delimiter="\t"):
        if r["index"] != "uzn" or r["variant"] not in {"ascii", "model"}:
            continue
        key = r["question"], r["source"]
        pair = pairs.setdefault(key, {})
        rank = 1 + int(r["above"])
        if r["variant"] in pair or int(r["tied"]) != 1 or not 1 <= rank <= 488:
            raise ValueError(f"Duplicate row, tied score or invalid rank at {key}")
        if not math.isclose(ndcg(rank), float(r["ndcg10"]), abs_tol=1e-12):
            raise ValueError(f"Discount mismatch at {key}")
        pair[r["variant"]] = rank
    return {key: (p["ascii"], p["model"]) for key, p in pairs.items()}


def combine(data, trim=False):
    e5, mini = data["e5_short.tsv"], data["mini.tsv"]
    et, mt = data["e5_short.trim.tsv"], data["mini.trim.tsv"]
    if e5.keys() != mini.keys() or et.keys() != mt.keys() or not et.keys() <= e5.keys():
        raise ValueError("Unpaired queries")
    if (
        len(e5) != 900
        or len(et) != 20
        or len({p for q, p in e5}) != 488
        or len({q for q, p in e5}) != 900
    ):
        raise ValueError("Unexpected dataset size")
    if trim:
        e5, mini = e5 | et, mini | mt
    return [(*key, *e5[key], *mini[key]) for key in sorted(e5)]


def category(r, k):
    pairs = r[2:4], r[4:6]
    if any(ndcg(a, k) != ndcg(b, k) for a, b in pairs):
        return "visible"
    return "below" if any(a != b for a, b in pairs) else "same"


def summarize(rows, k):
    flags = [category(r, k) for r in rows]
    return {tag: flags.count(tag) for tag in ("visible", "below", "same")}


def replay(data):
    original = combine(data)
    trimmed = combine(data, trim=True)
    for label, rows in (("original", original), ("trim", trimmed)):
        print(label, "k=10", summarize(rows, 10))
        for i, model in [(2, "E5"), (4, "MiniLM")]:
            delta = mean(ndcg(r[i + 1]) - ndcg(r[i]) for r in rows)
            print(model, f"{delta:+.6f}")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "question",
            "source",
            "e5_straight",
            "e5_modifier",
            "mini_straight",
            "mini_modifier",
            "cutoff_10",
        ]
    )
    writer.writerows((*r, category(r, 10)) for r in original)
    data_js = "const ranks = " + json.dumps(original, separators=(",", ":")) + ";\n"
    return {"ranks.csv": output.getvalue(), "ranks.js": data_js}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".work" / "records")
    parser.add_argument(
        "--write", action="store_true", help="Replace both derived files"
    )
    args = parser.parse_args()
    assets = ROOT / "docs" / "assets"
    files = replay({name: read(args.source, name) for name in HASHES})
    for name, contents in files.items():
        path = assets / name
        if args.write:
            path.write_bytes(contents.encode())
        elif path.read_bytes() != contents.encode():
            raise SystemExit(f"Mismatch in {name}")
        print("Verified", name)
