#!/usr/bin/env python3
"""发送播客邮件到 foxmail — 供 automation 调用"""
import smtplib
import sys
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path

SMTP_HOST = "smtp.qq.com"
SMTP_PORT = 587
SENDER = "kenzie123@foxmail.com"
PASSWORD = "noojwgljejlabcdj"
RECEIVER = "kenzie123@foxmail.com"


def send_podcast_email(md_path: str, mp3_path: str, subject: str = None):
    """发送包含 .md 和 .mp3 附件的邮件"""
    md_file = Path(md_path)
    mp3_file = Path(mp3_path)

    if not md_file.exists():
        print(f"[ERROR] MD not found: {md_path}")
        return False
    if not mp3_file.exists():
        print(f"[ERROR] MP3 not found: {mp3_path}")
        return False

    subject = subject or f"Podcast - {md_file.stem}"

    msg = MIMEMultipart()
    msg["From"] = SENDER
    msg["To"] = RECEIVER
    msg["Subject"] = subject

    body = f"""Kenzie 你好!

本周的播客已自动生成，请查收附件：

[MD] 文案: {md_file.name}
[MP3] 音频: {mp3_file.name}

文件大小：MD={md_file.stat().st_size:,}B, MP3={mp3_file.stat().st_size:,}B

---
自动生成 by CodeBuddy Automation
"""
    msg.attach(MIMEText(body, "plain", "utf-8"))

    # 附 MD
    with open(md_file, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", "attachment", filename=md_file.name)
        msg.attach(part)

    # 附 MP3
    with open(mp3_file, "rb") as f:
        part = MIMEBase("audio", "mpeg")
        part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", "attachment", filename=mp3_file.name)
        msg.attach(part)

    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
        server.starttls()
        server.login(SENDER, PASSWORD)
        server.sendmail(SENDER, RECEIVER, msg.as_string())
        server.quit()
        print(f"[OK] Email sent to {RECEIVER}")
        return True
    except Exception as e:
        print(f"[ERROR] Email failed: {e}")
        return False


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python _send_email.py <md_path> <mp3_path> [subject]")
        sys.exit(1)

    md_path = sys.argv[1]
    mp3_path = sys.argv[2]
    subject = sys.argv[3] if len(sys.argv) > 3 else None
    success = send_podcast_email(md_path, mp3_path, subject)
    sys.exit(0 if success else 1)
