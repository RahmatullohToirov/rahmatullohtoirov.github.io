"""Build or verify the research brief from six pinned project tables. Python 3.11+."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter
from html import escape
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "docs" / "findings.html"
SOURCES = json.loads((HERE / "sources.json").read_text())
OWNER = "RahmatullohToirov"


def load(source, workspace):
    rel = source["repo"] + "/" + source["file"]
    if workspace:
        data = (workspace / rel).read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/{OWNER}/{source['repo']}/{source['commit']}/{source['file']}"
        data = subprocess.check_output(
            ["curl", "-fsSL", "--retry", "3", "--max-time", "40", url]
        )
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError(f"Unexpected contents for {rel}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8")), delimiter="\t"))


def select(rows, **criteria):
    return [r for r in rows if all(r[k] == v for k, v in criteria.items())]


def search(rows):
    counts = []
    for lang in ["en", "uz"]:
        for model in ["E5 small int8", "Trigram BM25"]:
            sample = select(rows, query_lang="uz", doc_lang=lang, system=model)
            assert len(sample) == len({r["id"] for r in sample}) == 96
            # Other systems can have fractional credit from ties.
            scores = [float(r["Hit@1"]) for r in sample]
            assert set(scores) <= {0, 1}
            counts.append(int(sum(scores)))
    return counts


def reasoning(rows):
    # Target layouts are fixed by the replication plan before inference.
    counts = []
    for model in ["qwen-q4", "smol-q8", "qwen-q8"]:
        group = select(rows, model=model, language="en")
        target = [
            r
            for r in group
            if (r["rotation"], r["layout"]) in {("0", "BCA"), ("1", "CAB")}
        ]
        assert len(group) == 576 and len(target) == 288
        conflicts = select(target, detail="conflict")
        assert len(conflicts) == len(select(group, detail="conflict"))
        assert all(json.loads(r["response_json"]) == "A. True" for r in conflicts)
        counts.append(len(conflicts))
    return counts


def agents(rows):
    group = select(rows, agent="o4-mini", control="solo", plan="none")
    trials, perfect = [], []
    tasks = []
    for policy in ["standard", "workflow"]:
        sample = select(group, policy=policy)
        tasks.append({r["task"] for r in sample})
        assert len(sample) == len(tasks[-1]) == 114
        scores = [sum(int(r[f"trial_{i}"]) for i in range(4)) for r in sample]
        trials.append(sum(scores))
        perfect.append(scores.count(4))
    assert tasks[0] == tasks[1]
    return trials + perfect


def speech(rows):
    # Match by recording ID before comparing the edit counts. Within each pair
    # the reference length is fixed, so the direction matches the error rate.
    group = select(rows, lang="uz")
    auto, supplied = [
        {r["prompt"]: r for r in select(group, mode=m)} for m in ("auto", "supplied")
    ]
    assert len(group) == 690 and len(auto) == 345 and auto.keys() == supplied.keys()
    counts = Counter()
    for key, a in auto.items():
        b = supplied[key]
        assert (a["chars"], a["words"]) == (b["chars"], b["words"])
        if int(b["char_errors"]) < int(a["char_errors"]):
            delta = int(b["errors"]) - int(a["errors"])
            counts[(delta > 0) - (delta < 0)] += 1
    assert sum(counts.values()) == 297
    return [counts[-1], counts[0], counts[1]]


def inference(rows):
    counts = []
    for platform in ["apple", "x64", "arm"]:
        sample = select(rows, platform=platform, comparison="split_first")
        assert len(sample) == 96
        counts.append(sum(int(r["tested_ns"]) < int(r["baseline_ns"]) for r in sample))
    return counts


def feedback(rows):
    counts = []
    for policy in ["fixed", "adaptive", "novelty"]:
        sample = select(rows, gallery="uji", feedback="reference", policy=policy)
        assert len(sample) == 14 and sum(int(r["targets"]) for r in sample) == 2798
        assert sum(int(r["baseline"]) for r in sample) == 2551
        counts.append(
            sum(int(float(r["rescued"]) - float(r["broken"])) for r in sample)
        )
    return counts


# Label, denominator or common axis maximum, and whether to highlight a row.
CHARTS = {
    "search": (
        search,
        [
            ("English / E5", 96, True),
            ("English / BM25", 96, False),
            ("Uzbek / E5", 96, True),
            ("Uzbek / BM25", 96, False),
        ],
    ),
    "reasoning": (
        reasoning,
        [("Qwen Q4", 288, True), ("SmolLM2 Q8", 288, True), ("Qwen Q8", 288, False)],
    ),
    "agents": (
        agents,
        [
            ("Standard", 456, False),
            ("Workflow", 456, True),
            ("Standard", 114, False),
            ("Workflow", 114, True),
        ],
    ),
    "speech": (
        speech,
        [("Fewer", 297, False), ("Same", 297, False), ("More", 297, True)],
    ),
    "inference": (
        inference,
        [("Apple M5", 96, True), ("Linux x64", 96, True), ("Linux Arm64", 96, True)],
    ),
    "feedback": (
        feedback,
        [
            ("Fixed", 247, True),
            ("Adaptive", 247, True),
            ("Unfamiliar first", 247, False),
        ],
    ),
}


def chart(name, values, labels):
    html = []
    for i, (n, (label, maximum, accent)) in enumerate(zip(values, labels, strict=True)):
        if name == "agents" and i in {0, 2}:
            html.append(
                '<span class="measure">'
                + ("Successful attempts" if i == 0 else "Tasks solved 4 out of 4")
                + "</span>"
            )
        style = "metric-row accent" if accent else "metric-row"
        value = f"{n}/{maximum}" if name == "agents" else str(n)
        html.append(
            f'<div class="{style}"><span>{escape(label)}</span>'
            f'<span class="track" aria-hidden="true"><i style="width:{n / maximum:.3%}"></i></span>'
            f"<b>{value}</b></div>"
        )
    return "\n            ".join(html)


def render(workspace):
    fields = {}
    for name, (compute, labels) in CHARTS.items():
        source = SOURCES[name]
        values = compute(load(source, workspace))
        print(name, *values, flush=True)
        for i, n in enumerate(values):
            fields[f"{name}_{i}"] = str(n)
        fields[name + "_chart"] = chart(name, values, labels)
        base = f"https://github.com/{OWNER}/{source['repo']}/blob/{source['commit']}/"
        for key in ["report", "file"]:
            fields[f"{name}_{key}"] = base + source[key]
    return Template((HERE / "findings.template.html").read_text()).substitute(fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workspace",
        type=Path,
        help="Parent directory of the six local source repositories",
    )
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output = render(args.workspace)
    if args.write:
        PAGE.write_text(output)
    elif output != PAGE.read_text():
        raise SystemExit("The findings page differs from the pinned tables or template")
