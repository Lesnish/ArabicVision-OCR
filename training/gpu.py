"""Entrypoint of the isolated training container."""

import subprocess
import sys
from pathlib import Path

import paddle

from training.check_data import audit
from training.generate import generate

repo = Path("/opt/PaddleOCR")
if not paddle.device.is_compiled_with_cuda() or paddle.device.cuda.device_count() < 1:
    raise RuntimeError("No CUDA GPU in Docker")
paddle.set_device("gpu:0")
print(paddle.device.cuda.get_device_name(), paddle.ones([2, 2]).sum().item())
if len(sys.argv) != 2 or sys.argv[1] not in ("smoke", "full", "adapt", "v3"):
    raise SystemExit("Specify smoke, full, adapt or v3")
smoke = sys.argv[1] == "smoke"
adapt = sys.argv[1] == "adapt"
v3 = sys.argv[1] == "v3"
target = Path("artifacts", sys.argv[1] if smoke or adapt or v3 else "paddle").resolve()
if adapt:
    if not Path("artifacts/paddle/best_accuracy.pdparams").is_file():
        raise FileNotFoundError("Missing artifacts/paddle/best_accuracy.pdparams")
    if target.exists() and any(target.iterdir()):
        raise FileExistsError(
            "Archive artifacts/adapt before repeating this experiment"
        )
if v3:
    from training.mix import build_mix

    weights = Path("artifacts/adapt/best_accuracy.pdparams")
    if not weights.is_file() or weights.stat().st_size == 0:
        raise FileNotFoundError(f"V2 training weights missing: {weights}")
    if target.exists() and any(target.iterdir()):
        raise FileExistsError("V3 output already exists. No files replaced.")
    print("V3 from V2 best_accuracy, 70000 train / 3000 validation", flush=True)
    folder = build_mix(
        Path("data"),
        ["NotoNaskhArabic-Regular.ttf", "NotoKufiArabic-Regular.ttf", "DejaVuSans.ttf"],
    )
else:
    count = 100 if smoke else 15000 if adapt else 50000
    folder = Path("data") / ("pilot" if smoke else "adapt" if adapt else "large")
    if not (folder / "test.txt").exists():
        generate(
            folder,
            count,
            [
                "NotoNaskhArabic-Regular.ttf",
                "NotoKufiArabic-Regular.ttf",
                "DejaVuSans.ttf",
            ],
            varied=adapt,
        )
    print("Checking dataset", folder, flush=True)
    audit(folder)
    if (
        sum(
            len((folder / (s + ".txt")).read_text(encoding="utf8").splitlines())
            for s in ["train", "val", "test"]
        )
        != count
    ):
        raise ValueError("Different dataset size")
subprocess.run(
    [
        sys.executable,
        "-m", "training.prepare_paddle",
        str(repo),
        "--data",
        str(folder),
        "--batch",
        "2",
    ]
    + (
        ["--v3", "--epochs", "3"]
        if v3
        else ["--smoke"]
        if smoke
        else ["--adapt", "--epochs", "1"]
        if adapt
        else []
    ),
    check=True,
)
subprocess.run(
    [sys.executable, "tools/train.py", "-c", "arabicvision.yaml"], cwd=repo, check=True
)
best = target / "best_accuracy"
if not best.with_suffix(".pdparams").is_file():
    best = target / "latest"
subprocess.run(
    [
        sys.executable,
        "tools/export_model.py",
        "-c",
        "arabicvision.yaml",
        "-o",
        f"Global.pretrained_model={best}",
        f"Global.save_inference_dir={target}/export",
    ],
    cwd=repo,
    check=True,
)
