"""Foundation model stage."""
from .stage_transformer import run as _run


def run(log=print) -> dict:
    return _run(log, key="prithvi_scratch")
