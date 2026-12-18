import subprocess
import sys

import pytest
from PIL import Image

from training.check_data import audit


def test_dataset_split_isolation(tmp_path):
    for split, label in zip(("train", "val", "test"), ("كتاب", "قلم", "مدرسة")):
        (tmp_path / split).mkdir()
        Image.new("L", (16, 8)).save(tmp_path / split / "1.png")
        (tmp_path / f"{split}.txt").write_text(f"{split}/1.png\t{label}\n", encoding="utf8")
    audit(tmp_path)
    for invalid in ("test/1.png\tكتاب", "train/1.png\tبيت", ""):
        (tmp_path / "test.txt").write_text(invalid, encoding="utf8")
        with pytest.raises(ValueError):
            audit(tmp_path)


@pytest.mark.parametrize("args", [["generate.py"], ["-m", "training.generate"]])
def test_generator_help(args):
    result = subprocess.run([sys.executable, *args, "--help"], check=True,
                            capture_output=True, text=True, timeout=15)
    assert "--count" in result.stdout
