"""Build or verify the research brief from six pinned project tables. Python 3.11+."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter
from html import escape
from itertools import product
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


def policy_panel(rows):
    """Pair tasks, then compare all success thresholds with four trials held fixed."""
    by_policy = {}
    for r in rows:
        key = (r["agent"], r["control"], r["plan"], r["policy"])
        sample = by_policy.setdefault(key, {})
        trials = [int(r[f"trial_{i}"]) for i in range(4)]
        if not set(trials) <= {0, 1} or sum(trials) != int(r["passed"]):
            raise ValueError("Invalid task score")
        if r["task"] in sample:
            raise ValueError("Repeated task in policy")
        sample[r["task"]] = sum(trials)

    panel = []
    if len(by_policy) != 16:
        raise ValueError("Expected 16 conditions")
    expected = next(iter(by_policy.values())).keys()
    for agent, control, plan in product(
        ("o4-mini", "GPT-4.1"), ("solo", "shared"), ("none", "oracle")
    ):
        std, flow = (
            by_policy[agent, control, plan, p] for p in ("standard", "workflow")
        )
        if len(std) != 114 or not expected == std.keys() == flow.keys():
            raise ValueError("The 114 task IDs must agree across all conditions")
        for k in range(1, 5):
            a = {t for t, n in std.items() if n >= k}
            b = {t for t, n in flow.items() if n >= k}
            panel.append(
                dict(
                    agent=agent,
                    control=control,
                    plan=plan,
                    minimum=k,
                    standard=len(a),
                    workflow=len(b),
                    gained=len(b - a),
                    lost=len(a - b),
                    both=len(a & b),
                    neither=len(expected - (a | b)),
                )
            )
    return panel


def export_counts(panel):
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=list(panel[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(panel)
    return text.getvalue()


def table_body(panel):
    lines = []
    for row in panel[:4]:
        values = [row[field] for field in ("standard", "workflow", "gained", "lost")]
        delta = row["workflow"] - row["standard"]
        cells = "".join(
            f"<td>{v}</td>" for v in values + [f"{delta:+d}" if delta else "0"]
        )
        lines.append(f'<tr><th scope="row">{row["minimum"]}/4</th>{cells}</tr>')
    return "\n".join(lines)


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
        rows = load(source, workspace)
        if name == "agents":
            panel = policy_panel(rows)
            fields["initial_rows"] = table_body(panel)
            # Only the aggregate counts and fixed labels enter the HTML.
            fields["threshold_data"] = json.dumps(panel, separators=(",", ":")).replace(
                "<", r"\u003c"
            )
        values = compute(rows)
        print(name, *values, flush=True)
        for i, n in enumerate(values):
            fields[f"{name}_{i}"] = str(n)
        fields[name + "_chart"] = chart(name, values, labels)
        base = f"https://github.com/{OWNER}/{source['repo']}/blob/{source['commit']}/"
        for key in ["report", "file"]:
            fields[f"{name}_{key}"] = base + source[key]
    template = Template((HERE / "findings.template.html").read_text())
    return {
        PAGE: template.substitute(fields),
        PAGE.parent / "assets" / "thresholds.csv": export_counts(panel),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workspace",
        type=Path,
        help="Parent directory of the six local source repositories",
    )
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for target, output in render(args.workspace).items():
        if args.write:
            target.write_text(output)
        elif output != target.read_text():
            raise SystemExit(
                f"{target.name} differs from the pinned tables or template"
            )
