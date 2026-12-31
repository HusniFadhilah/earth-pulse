"""A small U-Net for land-cover segmentation on sparse (ignore-index) pseudo-labels, sized for CPU."""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

IGNORE = 255
CHANNELS = ["blue", "green", "red", "rededge1", "nir", "swir16", "swir22", "ndvi", "mndwi", "ndbi",
            "ndvi_p10", "ndvi_p90"]


def _block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                         nn.Conv2d(o, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class UNet(nn.Module):
    def __init__(self, in_channels: int, n_classes: int, base: int = 24):
        super().__init__()
        self.e1, self.e2, self.e3 = _block(in_channels, base), _block(base, base * 2), _block(base * 2, base * 4)
        self.pool = nn.MaxPool2d(2)
        self.u2 = nn.ConvTranspose2d(base * 4, base * 2, 2, stride=2)
        self.d2 = _block(base * 4, base * 2)
        self.u1 = nn.ConvTranspose2d(base * 2, base, 2, stride=2)
        self.d1 = _block(base * 2, base)
        self.head = nn.Conv2d(base, n_classes, 1)

    def forward(self, x):
        a = self.e1(x)
        b = self.e2(self.pool(a))
        c = self.e3(self.pool(b))
        b = self.d2(torch.cat([self.u2(c), b], 1))
        return self.head(self.d1(torch.cat([self.u1(b), a], 1)))


def stack_channels(comp: dict) -> np.ndarray:
    """(C, H, W) float32 with NaN where there is no observation."""
    b = comp["bands"]
    with np.errstate(invalid="ignore", divide="ignore"):
        nd = lambda x, y: (x - y) / (x + y)
        extra = [nd(b["nir"], b["red"]), nd(b["green"], b["swir16"]), nd(b["swir16"], b["nir"])]
    layers = [b[n] for n in CHANNELS[:7]] + extra + [comp["ndvi_p10"], comp["ndvi_p90"]]
    out = np.stack(layers).astype("float32")
    out[~np.isfinite(out)] = np.nan
    return out


def normalisation(x: np.ndarray, where: np.ndarray):
    values = x[:, where]
    return np.nanmean(values, 1).astype("float32"), (np.nanstd(values, 1) + 1e-6).astype("float32")


def normalise(x: np.ndarray, mean, std) -> np.ndarray:
    out = (x - mean[:, None, None]) / std[:, None, None]
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0).astype("float32")


def train(x: np.ndarray, target: np.ndarray, n_classes: int, steps: int = 900, batch: int = 16, patch: int = 64,
          seed: int = 42, log=print) -> UNet:
    """`target` holds class indices 0..n-1, IGNORE elsewhere. Patches are centred on rarer classes too."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    h, w = target.shape
    pools = [np.flatnonzero(target.ravel() == k) for k in range(n_classes)]
    counts = np.array([len(p) for p in pools], dtype="float64")
    weight = 1 / np.sqrt(np.maximum(counts, 1))
    weight = torch.tensor(weight / weight.mean(), dtype=torch.float32)
    present = [k for k in range(n_classes) if len(pools[k])]
    model = UNet(x.shape[0], n_classes)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=steps)
    loss_fn = nn.CrossEntropyLoss(weight=weight, ignore_index=IGNORE)
    model.train()
    running = 0.0
    for step in range(steps):
        xs, ys = [], []
        for _ in range(batch):
            pool = pools[present[rng.integers(len(present))]]
            r, c = divmod(int(pool[rng.integers(len(pool))]), w)
            r = int(np.clip(r - rng.integers(patch), 0, h - patch))
            c = int(np.clip(c - rng.integers(patch), 0, w - patch))
            xp, yp = x[:, r:r + patch, c:c + patch], target[r:r + patch, c:c + patch]
            k = int(rng.integers(4))
            xp, yp = np.rot90(xp, k, (1, 2)), np.rot90(yp, k)
            if rng.random() < 0.5:
                xp, yp = xp[:, :, ::-1], yp[:, ::-1]
            xs.append(xp.copy())
            ys.append(yp.copy())
        logits = model(torch.from_numpy(np.stack(xs)))
        loss = loss_fn(logits, torch.from_numpy(np.stack(ys).astype("int64")))
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        running += float(loss.detach())
        if (step + 1) % 150 == 0:
            log(f"    step {step + 1}/{steps} loss {running / 150:.3f}")
            running = 0.0
    return model.eval()


@torch.no_grad()
def predict_proba(model: UNet, x: np.ndarray, tile: int = 256, margin: int = 32) -> np.ndarray:
    """Tiled inference; only the centre of each tile is kept so patch edges do not show."""
    n_classes = model.head.out_channels
    _, h, w = x.shape
    inner = tile - 2 * margin
    padded = np.pad(x, ((0, 0), (margin, margin + inner), (margin, margin + inner)), mode="reflect")
    out = np.zeros((n_classes, h, w), "float32")
    for r in range(0, h, inner):
        for c in range(0, w, inner):
            t = torch.from_numpy(padded[:, r:r + tile, c:c + tile].copy())[None]
            p = torch.softmax(model(t), 1)[0].numpy()[:, margin:margin + inner, margin:margin + inner]
            out[:, r:r + inner, c:c + inner] = p[:, :min(inner, h - r), :min(inner, w - c)]
    return out
