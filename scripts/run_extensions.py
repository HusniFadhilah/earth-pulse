#!/usr/bin/env python3
"""Run extension stages on the finished pilot: radar, landsat, deep, transformer, deeplab, futures, sample, modules, shift."""
import importlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

for stage in sys.argv[1:] or ["radar", "landsat", "deep", "transformer", "deeplab", "prithvi", "prithvi_scratch", "flood", "futures", "sample", "modules", "shift"]:
    t = time.time()
    importlib.import_module(f"earthpulse.stage_{stage}").run(log=lambda m: print(m, flush=True))
    print(f"== {stage} done in {time.time() - t:.0f}s", flush=True)
