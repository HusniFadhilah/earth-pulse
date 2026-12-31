"""Prithvi-EO 2.0 tiny (NASA / IBM, Apache-2.0) as a pretrained encoder for land-cover segmentation.

The encoder is re-implemented here (plain ViT with 3-D sine/cosine positions) so no downloaded code is
executed; weights are read with `weights_only=True`. Outputs were checked against the reference
implementation (see tests). One dry-season composite is used as a single time step; the optional
date and location embeddings of the published model are not used.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from . import deep

REPO = "ibm-nasa-geospatial/Prithvi-EO-2.0-tiny-TL"
FILE = "Prithvi_EO_V2_tiny_TL.pt"
SHA256 = "d47326db9bad502b611f73e3e3f3a0e68b7b82640d67c22c795417f7209f8d70"
WEIGHTS = Path(__file__).resolve().parents[2] / "data" / "cache" / "prithvi" / FILE

# the model's six HLS bands (blue, green, red, narrow NIR, SWIR1, SWIR2) and their statistics x 1e-4
BAND_INDEX = [deep.CHANNELS.index(n) for n in ("blue", "green", "red", "nir", "swir16", "swir22")]
HLS_MEAN = np.array([1087, 1342, 1433, 2734, 1958, 1363], "float32") / 1e4
HLS_STD = np.array([2248, 2179, 2178, 1850, 1242, 1049], "float32") / 1e4
DIM, DEPTH, HEADS, PATCH, TRAIN_GRID = 192, 12, 3, 16, 14


def download(path: Path = WEIGHTS) -> Path:
    if not path.exists():
        import requests
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(f"https://huggingface.co/{REPO}/resolve/main/{FILE}", timeout=600)
        r.raise_for_status()
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError(f"{path.name}: checksum differs from the recorded release")
    return path


def normalisation(x: np.ndarray, where: np.ndarray):
    """Training statistics, except the six encoder bands which keep the statistics the model was pretrained with."""
    mean, std = deep.normalisation(x, where)
    mean[BAND_INDEX], std[BAND_INDEX] = HLS_MEAN, HLS_STD
    return mean, std


def _sincos(dim: int, positions: np.ndarray) -> np.ndarray:
    omega = 1.0 / 10000 ** (np.arange(dim // 2, dtype=np.float64) / (dim / 2.0))
    angle = np.outer(positions.reshape(-1), omega)
    return np.concatenate([np.sin(angle), np.cos(angle)], axis=1)


def position_embedding(h: int, w: int) -> torch.Tensor:
    """(1, h*w, DIM) for one frame: computed on the 14 x 14 training grid, then resized like the reference."""
    g = TRAIN_GRID
    wd, td = DIM // 16 * 6, DIM // 16 * 4
    pos = np.concatenate([np.tile(_sincos(wd, np.arange(g)), (g, 1)),
                          np.repeat(_sincos(wd, np.arange(g)), g, axis=0),
                          np.repeat(_sincos(td, np.arange(1)), g * g, axis=0)], axis=1)
    pos = torch.from_numpy(pos).float()[None]
    if (h, w) == (g, g):
        return pos
    grid = pos.reshape(1, g, g, DIM).permute(0, 3, 1, 2)
    return F.interpolate(grid, size=(h, w), mode="bicubic", align_corners=True).permute(0, 2, 3, 1).reshape(1, h * w, DIM)


class _Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.qkv, self.proj = nn.Linear(DIM, DIM * 3), nn.Linear(DIM, DIM)

    def forward(self, x):
        n, t, c = x.shape
        q, k, v = self.qkv(x).reshape(n, t, 3, HEADS, c // HEADS).permute(2, 0, 3, 1, 4)
        return self.proj(F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(n, t, c))


class _Mlp(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1, self.fc2 = nn.Linear(DIM, DIM * 4), nn.Linear(DIM * 4, DIM)

    def forward(self, x):
        return self.fc2(F.gelu(self.fc1(x)))


class _Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm1, self.attn, self.norm2, self.mlp = nn.LayerNorm(DIM), _Attention(), nn.LayerNorm(DIM), _Mlp()

    def forward(self, x):
        x = x + self.attn(self.norm1(x))
        return x + self.mlp(self.norm2(x))


class _PatchEmbed(nn.Module):
    def __init__(self):
        super().__init__()
        self.proj = nn.Conv3d(6, DIM, (1, PATCH, PATCH), stride=(1, PATCH, PATCH))

    def forward(self, x):                                   # (N, 6, H, W)
        return self.proj(x[:, :, None]).flatten(2).transpose(1, 2)


class Encoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.cls_token = nn.Parameter(torch.zeros(1, 1, DIM))
        nn.init.normal_(self.cls_token, std=0.02)
        self.patch_embed = _PatchEmbed()
        self.blocks = nn.ModuleList(_Block() for _ in range(DEPTH))
        self.norm = nn.LayerNorm(DIM)

    def load(self, path: Path) -> None:
        state = torch.load(path, map_location="cpu", weights_only=True)
        state = state.get("model", state)
        own = {k: state[f"encoder.{k}"] for k in self.state_dict()}     # KeyError if the release changes
        self.load_state_dict(own, strict=True)

    def forward(self, x, taps=(2, 5, 8, 11)) -> list[torch.Tensor]:
        """Feature maps (N, DIM, H/16, W/16) after the tapped blocks; the last one is normalised."""
        h, w = x.shape[-2] // PATCH, x.shape[-1] // PATCH
        tokens = self.patch_embed(x) + position_embedding(h, w)
        tokens = torch.cat([self.cls_token.expand(len(x), -1, -1), tokens], 1)    # its position is zero
        out = []
        for i, block in enumerate(self.blocks):
            tokens = block(tokens)
            if i in taps:
                t = self.norm(tokens) if i == DEPTH - 1 else tokens
                out.append(t[:, 1:].transpose(1, 2).reshape(len(x), DIM, h, w))
        return out


class PrithviSeg(nn.Module):
    """Prithvi encoder on a 2x upsampled patch (one token per 80 m) plus a full-resolution convolutional path."""

    def __init__(self, in_channels: int, n_classes: int, weights: Path | None = WEIGHTS, upscale: int = 2):
        super().__init__()
        self.upscale = upscale
        self.encoder = Encoder()
        if weights is not None:
            self.encoder.load(weights)
        self.project = nn.Sequential(nn.Conv2d(DIM * 4, 96, 1, bias=False), nn.BatchNorm2d(96), nn.GELU())
        self.stem = nn.Sequential(deep._conv(in_channels, 48), deep._conv(48, 48))
        self.fuse = deep._conv(96 + 48, 64)
        self.head = nn.Conv2d(64, n_classes, 1)

    def param_groups(self, lr: float) -> list[dict]:
        rest = [p for n, p in self.named_parameters() if not n.startswith("encoder.")]
        return [dict(params=list(self.encoder.parameters()), lr=lr / 3), dict(params=rest, lr=lr)]

    def forward(self, x):
        bands = F.interpolate(x[:, BAND_INDEX], scale_factor=self.upscale, mode="bilinear", align_corners=False)
        deep_features = self.project(torch.cat(self.encoder(bands), 1))
        deep_features = F.interpolate(deep_features, size=x.shape[-2:], mode="bilinear", align_corners=False)
        return self.head(self.fuse(torch.cat([deep_features, self.stem(x)], 1)))
