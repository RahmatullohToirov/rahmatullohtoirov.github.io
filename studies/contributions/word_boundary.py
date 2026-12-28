"""Run the four pinned SubstituteWords implementations against raw Uzbek prompts."""

from sources import FLEURS, GITHUB, verified_text

REVISIONS = [
    (
        "Upstream",
        "jitsi",
        "2227002889f20f3fb19d523eeb322732cb67b431",
        "536068d99fbea247ecd5ef0c160e35264672707a197fb2352f8df21cf7fae34f",
        10,
    ),
    (
        "Initial PR 141",
        "loppyy100",
        "e89a2e74450476f031d2e2ea111ed5d26db865cb",
        "b33f051b462c83fdda1df7b1c705a54ce3b38e91641fc645ba5933d88ab65ddc",
        6,
    ),
    (
        "Review patch",
        "RahmatullohToirov",
        "1fc7f859bfb40606487cccac48ffe287a0e4b8d3",
        "8999042b3dab3f49f42322649bf10facf2400b41084d9f7ee354448ee00db242",
        0,
    ),
    (
        "Revised PR 141",
        "loppyy100",
        "9d3d123e144ae45860b79352ae02f3c8d6d3c9ef",
        "f94e00c33b4a26b59c3c110c3d7369283857e7dea120d778f1b20a0d702405f2",
        0,
    ),
]


def prompts():
    data = verified_text(
        "uz_uz.tsv",
        f"https://huggingface.co/datasets/google/fleurs/resolve/{FLEURS}/data/uz_uz/test.tsv",
        "8458cea9dea4f00f297a3e6f07c570e761dd98891deed27149d92f418fdc2118",
    )
    texts = {}
    for line in data.splitlines():
        key, _, text, *_ = line.split("\t")
        prior = texts.setdefault(key, text)
        assert prior == text
    assert len(texts) == 345
    return texts


def check(texts, label, owner, revision, digest, count):
    # The module is self-contained. Check its bytes before running it.
    url = f"{GITHUB}/{owner}/jiwer/{revision}/src/jiwer/transforms.py"
    code = verified_text(f"transforms-{revision}.py", url, digest)
    module = {"__name__": "jiwer.transforms"}
    exec(compile(code, url, "exec"), module)
    word, replacement = "tog'", "togʻ"
    normalize = module["SubstituteWords"]({word: replacement})
    # In this split the standalone occurrences are whitespace-delimited.
    mismatches = []
    for key, text in texts.items():
        expected = [replacement if t == word else t for t in text.split()]
        if normalize(text).split() != expected:
            mismatches.append(key)
    print(label, len(mismatches), "mismatches", sorted(mismatches))
    assert len(mismatches) == count
    if count == 0:
        assert normalize("tog' tog'lar tog',") == "togʻ tog'lar togʻ,"
        assert module["SubstituteWords"]({"'re": " are"})("you're") == "you are"


if __name__ == "__main__":
    texts = prompts()
    for revision in REVISIONS:
        check(texts, *revision)
