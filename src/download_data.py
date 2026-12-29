"""Fetch the raw data into data/raw.

Source: the Complete Journey one-year edition, as packaged on PyPI
(completejourney_py 0.1.0). Files already present are never overwritten; every file
is checked against a SHA-256 hash so results are reproducible.
"""
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from config import RAW

PACKAGE = "completejourney_py==0.1.0"
SHA256 = {
    "campaign_descriptions.parquet":
        "50850beea46c52b7c71ed57e2f7027b0737fdef3b3c95bb628465425e8621216",
    "campaigns.parquet":
        "5038e291ea3188f0bd3a0e429412ff29111c4f743b5a364c4cb6d86b7f4b24a4",
    "coupon_redemptions.parquet":
        "4197ed2c17ce66b614d2acc3ee9768a42a6aaa3be5ed62ecf35cef17da2299f8",
    "coupons.parquet":
        "2c4b102aa2245f5ac229e263f90f0b54263c4a83d352df14f7fa3f49f25fc05e",
    "demographics.parquet":
        "84b97b9726bb7d9bddd7275cec65da8d0a820625e19fda1cfc379b7fb0ebfaed",
    "products.parquet":
        "09210f88a318b1a3db5080a7a900ca02c2ee4dbb8594a82727983cb0b12762c3",
    "promotions.parquet":
        "87a1a8f0e316818dcda8396376a38c3517645f8800ff17fc7814a840693ac56f",
    "transactions.parquet":
        "76623b3d04ca2dcac426759f5b8955c3264b0e9d98066d2ab7a1b10d76e18925",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    missing = [f for f in SHA256 if not (RAW / f).exists()]
    if missing:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-m", "pip", "download", PACKAGE, "--no-deps",
                            "--only-binary=:all:", "-d", tmp, "-q"], check=True)
            with zipfile.ZipFile(next(Path(tmp).glob("*.whl"))) as wheel:
                for name in missing:
                    (RAW / name).write_bytes(wheel.read(f"completejourney_py/data/{name}"))
    bad = [f for f, h in SHA256.items() if digest(RAW / f) != h]
    if bad:
        raise SystemExit(f"Raw files differ from the expected version: {bad}")
    print(f"Raw data ready: {len(SHA256)} files verified in data/raw")


if __name__ == "__main__":
    main()
