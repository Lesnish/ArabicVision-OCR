import sys
from pathlib import Path

from training.train import CRNN, DataLoader, Lines, itertools, score, torch

torch.set_num_threads(3)
checkpoint = torch.load(sys.argv[1], map_location="cpu", weights_only=True)
vocab = checkpoint["vocab"]
model = CRNN(len(vocab))
model.load_state_dict(checkpoint["state"])
model.eval()
pairs = []
with torch.no_grad():
    for images, labels in DataLoader(
        Lines("test", Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data")), 16
    ):
        for ref, ids in zip(labels, model(images).argmax(-1).T.tolist()):
            pairs.append(
                (ref, "".join(vocab[k] for k, _ in itertools.groupby(ids) if k))
            )
print(checkpoint["epoch"], score(pairs))
