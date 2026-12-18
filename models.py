"""Fetch pinned official OCR artifacts with integrity verification."""

import hashlib
import sys
import tarfile
import urllib.request
from pathlib import Path

base = "https://paddle-model-ecology.bj.bcebos.com/paddlex/"
name = "arabic_PP-OCRv5_mobile_rec"
root = Path("models")


def fetch(url, sha):
    root.mkdir(exist_ok=True)
    dest = root / url.split("/")[-1]
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
        urllib.request.urlretrieve(base + url, dest)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
        raise ValueError("checksum mismatch")
    return dest


if __name__ == "__main__":
    if "--training" in sys.argv:
        fetch(
            "official_pretrained_model/" + name + "_pretrained.pdparams",
            "67bfef7d6304fc05ad5846c65e2e4e2587218a2b1de1c46989d7abc1a7a2d855",
        )
    else:
        file = fetch(
            "official_inference_model/paddle3.0.0/" + name + "_infer.tar",
            "a25c1f96cd0cda485b942851b5afb4a95bc4041a56c295bb4439190d53ee0a14",
        )
        with tarfile.open(file) as package:
            package.extractall(root, filter="data")
        detector = fetch(
            "official_inference_model/paddle3.0.0/PP-OCRv5_mobile_det_infer.tar",
            "50446e5d01ac2a73d5319c89513281f6578414c888c602f9af13f93feefffc58",
        )
        with tarfile.open(detector) as package:
            package.extractall(root, filter="data")
