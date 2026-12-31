import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "scripts"))

import send_alert_email  # noqa: E402

from earthpulse import flood, prithvi  # noqa: E402


def test_flood_needs_dark_now_brighter_before_and_allowed():
    base = np.full((40, 40), -12.0)
    event = base.copy()
    event[5:15, 5:15] = -22.0                 # new water
    base[20:30, 20:30] = event[20:30, 20:30] = -22.0   # water in both
    event[5:15, 25:35] = -22.0                # new water, but excluded below
    event[35, 35] = -22.0                     # speckle
    allowed = np.ones((40, 40), bool)
    allowed[:, 25:] = False
    found = flood.candidates(event, base, allowed, water_db=-17.5)
    assert found[8:12, 8:12].all()
    assert not found[20:30, 20:30].any() and not found[:, 25:].any() and not found[35, 35]


def test_flood_ignores_unobserved_pixels():
    base = np.full((20, 20), -12.0)
    event = np.full((20, 20), np.nan)
    assert not flood.candidates(event, base, np.ones((20, 20), bool), water_db=-17.5).any()


def test_email_is_skipped_without_full_configuration(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("no connection expected")

    monkeypatch.setattr(send_alert_email.smtplib, "SMTP_SSL", fail)
    assert send_alert_email.main({"SMTP_HOST": "smtp.example.com"}) == 0


def test_email_message_marks_tests():
    env = dict(SMTP_USER="a@example.com", ALERT_EMAIL_TO="b@example.com", SUMMARY="12 ha", IS_TEST="true")
    msg = send_alert_email.message(env)
    assert "test" in msg["Subject"] and "12 ha" in msg.get_content()


def test_foundation_network_shapes_without_weights():
    import torch

    model = prithvi.PrithviSeg(12, 5, weights=None).eval()
    with torch.no_grad():
        assert model(torch.zeros(1, 12, 64, 64)).shape == (1, 5, 64, 64)
    assert len(model.param_groups(3e-3)) == 2
