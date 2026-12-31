"""DeepLabV3+-style network, trained and scored like the other deep models."""
from .stage_transformer import run as _run


def run(log=print) -> dict:
    return _run(log, key="deeplab")
