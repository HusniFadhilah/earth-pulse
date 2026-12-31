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


class _Attention(nn.Module):
    """Self-attention with spatially reduced keys and values (SegFormer's efficient attention)."""

    def __init__(self, dim: int, heads: int, reduction: int):
        super().__init__()
        self.reduce = nn.Conv2d(dim, dim, reduction, stride=reduction) if reduction > 1 else nn.Identity()
        self.norm_kv = nn.LayerNorm(dim)
        self.attn = nn.MultiheadAttention(dim, heads, batch_first=True)

    def forward(self, tokens, h, w):
        n, _, c = tokens.shape
        kv = self.reduce(tokens.transpose(1, 2).reshape(n, c, h, w)).flatten(2).transpose(1, 2)
        kv = self.norm_kv(kv)
        return self.attn(tokens, kv, kv, need_weights=False)[0]


class _Layer(nn.Module):
    def __init__(self, dim: int, heads: int, reduction: int):
        super().__init__()
        self.n1, self.n2 = nn.LayerNorm(dim), nn.LayerNorm(dim)
        self.attn = _Attention(dim, heads, reduction)
        self.up, self.down = nn.Linear(dim, dim * 4), nn.Linear(dim * 4, dim)
        self.dw = nn.Conv2d(dim * 4, dim * 4, 3, padding=1, groups=dim * 4)   # Mix-FFN position cue

    def forward(self, tokens, h, w):
        tokens = tokens + self.attn(self.n1(tokens), h, w)
        y = self.up(self.n2(tokens))
        y = self.dw(y.transpose(1, 2).reshape(len(y), -1, h, w)).flatten(2).transpose(1, 2)
        return tokens + self.down(nn.functional.gelu(y))


class MiniSegFormer(nn.Module):
    """A compact SegFormer-style network: three attention stages and an all-MLP decoder.

    Trained from scratch; it is not the published SegFormer-B0 and has no pretrained weights.
    """

    def __init__(self, in_channels: int, n_classes: int, dims=(32, 64, 128), decoder: int = 64):
        super().__init__()
        self.embed, self.layers, self.norms = nn.ModuleList(), nn.ModuleList(), nn.ModuleList()
        previous = in_channels
        for dim, heads, reduction in zip(dims, (1, 2, 4), (4, 2, 1)):
            self.embed.append(nn.Conv2d(previous, dim, 3, stride=2, padding=1))
            self.layers.append(nn.ModuleList([_Layer(dim, heads, reduction)]))
            self.norms.append(nn.LayerNorm(dim))
            previous = dim
        self.project = nn.ModuleList([nn.Conv2d(d, decoder, 1) for d in dims])
        # full-resolution skip so single 10 m pixels are not lost to the first downsampling
        self.stem = nn.Sequential(nn.Conv2d(in_channels, decoder, 3, padding=1), nn.GELU())
        self.fuse = nn.Sequential(nn.Conv2d(decoder * 4, decoder, 1, bias=False), nn.BatchNorm2d(decoder), nn.ReLU())
        self.head = nn.Conv2d(decoder, n_classes, 1)

    def forward(self, x):
        size = x.shape[-2:]
        features, y = [self.stem(x)], x
        for embed, layers, norm, project in zip(self.embed, self.layers, self.norms, self.project):
            y = embed(y)
            n, c, h, w = y.shape
            tokens = y.flatten(2).transpose(1, 2)
            for layer in layers:
                tokens = layer(tokens, h, w)
            y = norm(tokens).transpose(1, 2).reshape(n, c, h, w)
            features.append(nn.functional.interpolate(project(y), size=size, mode="bilinear", align_corners=False))
        return self.head(self.fuse(torch.cat(features, 1)))


def _conv(i, o, stride=1, dilation=1, kernel=3):
    return nn.Sequential(
        nn.Conv2d(i, o, kernel, stride=stride, padding=dilation * (kernel // 2), dilation=dilation, bias=False),
        nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class MiniDeepLab(nn.Module):
    """A compact DeepLabV3+-style network: dilated convolutions, atrous pyramid pooling, low-level skip.

    Trained from scratch without a pretrained backbone; it is not the published DeepLabV3+.
    """

    def __init__(self, in_channels: int, n_classes: int, base: int = 32):
        super().__init__()
        self.low = nn.Sequential(_conv(in_channels, base), _conv(base, base))
        self.down = nn.Sequential(_conv(base, base * 2, stride=2), _conv(base * 2, base * 2),
                                  _conv(base * 2, base * 4, stride=2), _conv(base * 4, base * 4, dilation=2))
        self.aspp = nn.ModuleList([_conv(base * 4, base * 2, kernel=1)]
                                  + [_conv(base * 4, base * 2, dilation=d) for d in (2, 4, 6)])
        self.pooled = nn.Sequential(nn.Conv2d(base * 4, base * 2, 1), nn.ReLU(inplace=True))
        self.merge = _conv(base * 10, base * 2, kernel=1)
        self.reduce = _conv(base, base // 2, kernel=1)
        self.decode = nn.Sequential(_conv(base * 2 + base // 2, base * 2), _conv(base * 2, base))
        self.head = nn.Conv2d(base, n_classes, 1)

    def forward(self, x):
        low = self.low(x)
        deep = self.down(low)
        context = self.pooled(deep.mean((2, 3), keepdim=True)).expand(-1, -1, *deep.shape[-2:])
        y = self.merge(torch.cat([branch(deep) for branch in self.aspp] + [context], 1))
        y = nn.functional.interpolate(y, size=x.shape[-2:], mode="bilinear", align_corners=False)
        return self.head(self.decode(torch.cat([y, self.reduce(low)], 1)))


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
          seed: int = 42, log=print, factory=UNet, lr: float = 4e-3) -> nn.Module:
    """`target` holds class indices 0..n-1, IGNORE elsewhere. Patches are centred on rarer classes too."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    h, w = target.shape
    pools = [np.flatnonzero(target.ravel() == k) for k in range(n_classes)]
    counts = np.array([len(p) for p in pools], dtype="float64")
    weight = 1 / np.sqrt(np.maximum(counts, 1))
    weight = torch.tensor(weight / weight.mean(), dtype=torch.float32)
    present = [k for k in range(n_classes) if len(pools[k])]
    model = factory(x.shape[0], n_classes)
    # a model may ask for a lower rate on a pretrained part
    groups = model.param_groups(lr) if hasattr(model, "param_groups") else [dict(params=list(model.parameters()), lr=lr)]
    opt = torch.optim.AdamW(groups, lr=lr * 0.75, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, [g["lr"] for g in groups], total_steps=steps)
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
def predict_proba(model: nn.Module, x: np.ndarray, tile: int = 256, margin: int = 32) -> np.ndarray:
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
