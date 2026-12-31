#!/usr/bin/env python3
"""Email a Pulse Watch alert over an encrypted SMTP connection. Does nothing unless fully configured."""
from __future__ import annotations

import os
import smtplib
import ssl
import sys
from email.message import EmailMessage

REQUIRED = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "ALERT_EMAIL_TO")


def message(env) -> EmailMessage:
    test = env.get("IS_TEST") == "true"
    msg = EmailMessage()
    msg["Subject"] = "Pulse Watch: test email" if test else "Pulse Watch alert"
    msg["From"], msg["To"] = env["SMTP_USER"], env["ALERT_EMAIL_TO"]
    msg.set_content(("This is a test, not an alert.\n\n" if test else "") + env.get("SUMMARY", "").strip() + "\n")
    return msg


def main(env=os.environ) -> int:
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        print(f"Direct email not configured (missing {', '.join(missing)}); skipped.")
        return 0
    port = int(env.get("SMTP_PORT") or 465)
    context = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(env["SMTP_HOST"], port, context=context, timeout=60)
    else:
        server = smtplib.SMTP(env["SMTP_HOST"], port, timeout=60)
    with server:
        if port != 465:
            server.starttls(context=context)
        server.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
        server.send_message(message(env))
    print("Alert email sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
