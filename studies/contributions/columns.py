"""Read only the requested metadata columns, avoiding audio payloads."""

import io
import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256

import pyarrow.parquet as pq
from sources import CACHE, curl
from sources import FLEURS as PIN

# Check the selected values independently of Parquet encoding details.
DIGESTS = {
    "uz_uz": "c35206000d7c66f2498e5fe3c57413ae26e122133f9c41340349cf39ae1db0bb",
    "en_us": "fe7d9b4ef257e89c479bbfe2c5d14e03f1f9d61f892f5acdfbe932302b11ebe1",
    "af_za": "c7f070ab4bdf0615d31bc847136444198cb680be0a6b07cfe8eadd0f48a3b337",
}


class Ranges(io.RawIOBase):
    def __init__(self, x):
        self.url = (
            f"https://huggingface.co/datasets/google/fleurs/resolve/{PIN}/{x['path']}"
        )
        self.size = x["size"]
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, n, whence=0):
        self.pos = [0, self.pos, self.size][whence] + n
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        n = min(n, self.size - self.pos) if n >= 0 else self.size - self.pos
        if n == 0:
            return b""
        data = self.part(self.pos, n)
        assert len(data) == n, (len(data), n)
        self.pos += n
        return data

    @lru_cache(None)
    def part(self, offset, n):
        assert n < 3_000_000
        return curl(
            "--max-filesize",
            "3200000",
            "--range",
            f"{offset}-{offset + n - 1}",
            self.url + f"?bytes={offset}-{offset + n - 1}",
        )


def download(pair):
    lang, split = pair
    CACHE.mkdir(parents=True, exist_ok=True)
    output = CACHE / f"{lang}-{split}.parquet"
    if not output.exists():
        fetch(lang, split, output)
    table = pq.read_table(output)
    data = json.dumps(table.to_pylist(), ensure_ascii=False, sort_keys=True).encode()
    if sha256(data).hexdigest() != DIGESTS[lang]:
        raise ValueError(f"Unexpected records in {output.name}")
    return table


def fetch(lang, split, output):
    tree = json.loads(
        curl(
            f"https://huggingface.co/api/datasets/google/fleurs/tree/{PIN}/parquet-data/{lang}"
        )
    )
    files = [it for it in tree if "/" + split + "-" in it["path"]]
    assert len(files) == 1
    reader = pq.ParquetFile(Ranges(files[0]), pre_buffer=False)
    table = reader.read(columns=["id", "transcription", "path"], use_threads=False)
    pq.write_table(table, output)


def load_splits():
    splits = [("af_za", "train"), ("en_us", "test"), ("uz_uz", "test")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        return {
            f"{lang}-{split}": table
            for (lang, split), table in zip(
                splits, pool.map(download, splits), strict=True
            )
        }
