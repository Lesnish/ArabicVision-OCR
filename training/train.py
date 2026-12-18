"""Small right-to-left CRNN baseline. Input is a cropped Arabic line."""

import argparse
import itertools
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset

from experiments.evaluate import score


class Lines(Dataset):
    def __init__(self, split, root=Path("data")):
        self.root = root
        self.rows = [
            x.split("\t")
            for x in Path(root, split + ".txt").read_text(encoding="utf8").splitlines()
        ]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        path, label = self.rows[i]
        with Image.open(Path(self.root, path)) as im:
            arr = np.asarray(im.convert("L").resize((384, 32)), dtype=np.float32)
        return torch.from_numpy(1 - arr / 255).unsqueeze(0), label


class CRNN(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1),
            nn.BatchNorm2d(16),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, (8, 3), padding=(0, 1)),
            nn.ReLU(),
        )
        self.rnn = nn.LSTM(64, 64, bidirectional=True)
        self.head = nn.Linear(128, n)

    def forward(self, x):
        seq = self.conv(x).squeeze(2).flip(2).permute(2, 0, 1)
        return self.head(self.rnn(seq)[0]).log_softmax(-1)


def run(epochs, batch, data=Path("data"), out=Path("best.pt"), weights=None, lr=0.002):
    torch.manual_seed(61)
    torch.set_num_threads(3)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    train = Lines("train", data)
    vocab = "~" + "".join(sorted(set("".join(label for _, label in train.rows))))
    model = CRNN(len(vocab)).to(device)
    if weights:
        checkpoint = torch.load(weights, map_location=device, weights_only=True)
        if checkpoint["vocab"] != vocab:
            raise ValueError("Incompatible training alphabet")
        model.load_state_dict(checkpoint["state"])
    out.parent.mkdir(exist_ok=True, parents=True)
    opt = torch.optim.AdamW(model.parameters(), lr=lr)
    best = float("inf")
    for epoch in range(epochs):
        model.train()
        for images, labels in DataLoader(train, batch, shuffle=True):
            pred = model(images.to(device))
            targets = torch.tensor(
                [vocab.index(c) for label in labels for c in label], device=device
            )
            loss = nn.CTCLoss()(
                pred,
                targets,
                torch.full((len(labels),), len(pred)),
                torch.tensor(list(map(len, labels))),
            )
            if not torch.isfinite(loss):
                raise ValueError("invalid CTC loss")
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
            opt.step()
        model.eval()
        pairs = []
        with torch.no_grad():
            for images, labels in DataLoader(Lines("val", data), batch):
                for ref, ids in zip(
                    labels, model(images.to(device)).argmax(-1).T.tolist()
                ):
                    pairs.append(
                        (ref, "".join(vocab[k] for k, _ in itertools.groupby(ids) if k))
                    )
        metrics = score(pairs)
        print(device, epoch + 1, loss.item(), metrics, flush=True)
        if metrics["CER"] < best:
            best = metrics["CER"]
            torch.save(
                dict(
                    state=model.state_dict(),
                    vocab=vocab,
                    epoch=epoch + 1,
                    metrics=metrics,
                ),
                out,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--weights", type=Path)
    p.add_argument("--out", type=Path, default=Path("best.pt"))
    p.add_argument("--lr", type=float, default=0.002)
    run(**vars(p.parse_args()))
