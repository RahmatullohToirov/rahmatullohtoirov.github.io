"""Read public research inputs from fixed revisions. Never fetch a moving branch."""

import subprocess
from hashlib import sha256
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / ".work" / "contributions"
FLEURS = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
GITHUB = "https://raw.githubusercontent.com"


def curl(*args):
    return subprocess.check_output(
        ["curl", "-fsSL", "--max-time", "60", "--retry", "2", *args]
    )


def verified_text(name, url, expected):
    if not __debug__:
        raise RuntimeError(
            "Run Python without -O to keep the regression checks enabled."
        )
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    data = path.read_bytes() if path.exists() else curl(url)
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected content for {name}")
    if not path.exists():
        path.write_bytes(data)
    return data.decode("utf-8")
