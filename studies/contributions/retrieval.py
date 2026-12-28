"""Exercise the card's text sampling code on the metadata projection of three public FLEURS splits."""

from columns import load_splits
from datasets import Dataset
from sources import verified_text

REVISION = "73b0505cb8c6fb2a19fddbeee3ec5a4fdedbcb62"
card = verified_text(
    "fleurs.md",
    f"https://huggingface.co/datasets/google/fleurs/raw/{REVISION}/README.md",
    "6cc945550f0435a5871d30cafa47a2800c9c46ea58d57132a0ee82b0b79f1ecf",
)
snippet = card.split("### 3. Retrieval")[1].split("```py\n")[1].split("```")[0]
compile(snippet, "README.md", "exec")
sample = compile(snippet[snippet.index("anchor =") :], "README.md", "exec")

expected = {
    "af_za-train": (1032, 829, 9),
    "en_us-test": (647, 350, 16),
    "uz_uz-test": (862, 345, 30),
}
for name, table in load_splits().items():
    # Placeholder for audio, which the sampling logic never inspects.
    data = Dataset(table).rename_column("path", "audio")
    rows = list(data)
    assert len(set(r["audio"] for r in rows)) == len(rows)
    ids = set(r["id"] for r in rows)
    conflicts = [
        (i, j)
        for i, row in enumerate(rows)
        for j in range(i + 1, min(len(rows), i + 20))
        if rows[j]["id"] == row["id"]
        and rows[j]["transcription"] == row["transcription"]
    ]
    assert (len(rows), len(ids), len(conflicts)) == expected[name]
    print(
        name,
        len(rows),
        "recordings",
        len(ids),
        "ids.",
        len(conflicts),
        "same-prompt pairs within 19 positions",
        conflicts[:1],
    )
    if name == "af_za-train":
        assert rows[252]["id"] == rows[267]["id"] == 219
        assert (252, 267) in conflicts
        assert rows[0]["id"] not in [r["id"] for r in rows[1:20]]
    if name == "uz_uz-test":
        uz = ids
    if name == "en_us-test":
        en = ids
    # Run the literal revised snippet on a view starting at each row.
    for i, r in enumerate(rows):
        view = data.select(list(range(i, len(rows))) + list(range(i)))
        ctx = {"train": view}
        exec(sample, ctx)
        neg = ctx["text_sample_neg"]
        assert (
            ctx["audio_input"] == r["audio"]
            and ctx["text_sample_pos"] == r["transcription"]
        )
        assert len(neg) == len(set(neg)) == 19 and r["transcription"] not in neg
        excluded = {x["transcription"] for x in rows if x["id"] == r["id"]}
        assert excluded.isdisjoint(neg)
    print("Passed every anchor in", name)
assert len(en & uz) == 345
print("Shared test IDs", len(en & uz))
