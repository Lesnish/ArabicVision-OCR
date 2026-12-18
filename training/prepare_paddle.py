"""Generate a small-batch fine-tuning config inside a PaddleOCR checkout."""

import argparse
import re
from pathlib import Path

import yaml

from models import name, root

parser = argparse.ArgumentParser()
parser.add_argument("repo", type=Path)
parser.add_argument("--data", type=Path, default=Path("data"))
parser.add_argument("--batch", type=int, default=2)
parser.add_argument("--epochs", type=int, default=3)
parser.add_argument("--smoke", action="store_true")
parser.add_argument("--v3", action="store_true")
parser.add_argument("--adapt", action="store_true")
parser.add_argument("--cpu", action="store_true")
a = parser.parse_args()
repo = a.repo.resolve()
if min(a.batch, a.epochs) < 1:
    raise SystemExit("Positive batch and epochs required")
config = yaml.safe_load(
    (repo / "configs/rec/PP-OCRv5/multi_language" / f"{name}.yaml").read_text(
        encoding="utf8"
    )
)
weights = root.resolve() / (name + "_pretrained")
if a.v3:
    weights = Path("artifacts/adapt/best_accuracy").resolve()
elif a.adapt:
    weights = Path("artifacts/paddle/best_accuracy").resolve()
if not weights.with_suffix(".pdparams").is_file():
    raise SystemExit("Run python models.py --training")
data = a.data.resolve()
target = data / "paddle"
target.mkdir(exist_ok=True)
alphabet = set(
    (repo / config["Global"]["character_dict_path"])
    .read_text(encoding="utf8")
    .splitlines()
) | {" "}
for stage, split in [("Train", "train"), ("Eval", "val")]:
    section = config[stage]
    path = data / (split + ".txt")
    if not path.is_file():
        raise SystemExit("Run python generate.py")
    # In this pinned PaddleOCR version the CTC encoder reads visual order.
    # Preserve the original logical-order labels for CRNN, exports and evaluation.
    records = path.read_text(encoding="utf8").splitlines()
    if a.smoke:
        records = records[: a.batch * (4 if stage == "Train" else 2)]
    path = target / (split + ("_smoke" if a.smoke else "") + ".txt")
    with path.open("w", encoding="utf8") as out:
        for record in records:
            image, label = record.split("\t")
            if not re.fullmatch("[ء-غف-ي ]{1,48}", label) or set(label) - alphabet:
                raise ValueError(label)
            print(image, label[::-1], sep="\t", file=out)
    section["dataset"].update(
        data_dir=(data.parent if a.v3 else data).as_posix(),
        label_file_list=[path.as_posix()],
    )
    section["loader"].update(batch_size_per_card=a.batch, num_workers=0)
config["Train"]["sampler"].update(first_bs=a.batch, fix_bs=True)
config["Global"].update(
    pretrained_model=weights.as_posix(),
    epoch_num=1 if a.smoke else a.epochs,
    use_gpu=not a.cpu,
    distributed=False,
    print_batch_step=1 if a.smoke else 25,
    save_model_dir=str(
        Path(
            "artifacts",
            "v3" if a.v3 else "smoke" if a.smoke else "adapt" if a.adapt else "paddle",
        ).resolve()
    ),
    eval_batch_step=[0, 2 if a.smoke else 2500 if a.v3 else 1000],
    save_epoch_step=1,
)
config["Optimizer"]["lr"].update(
    learning_rate=0.000003 if a.v3 else 0.000005 if a.adapt else 0.00005,
    warmup_epoch=0 if a.smoke or a.adapt or a.v3 else 1,
)


def extend(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "max_text_length":
                obj[key] = 48
            else:
                extend(value)
    elif isinstance(obj, list):
        for item in obj:
            extend(item)


extend(config)
(repo / "arabicvision.yaml").write_text(
    yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf8"
)
