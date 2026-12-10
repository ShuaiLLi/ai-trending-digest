"""SMTP 邮件发送（标准库 smtplib）。

无 SMTP 配置时不发送，仅打印提示。
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from . import config


def send(html_body: str, subject: str | None = None) -> bool:
    """发送 HTML 邮件。成功返回 True；无配置或失败返回 False。"""
    cfg = config.smtp_config()
    if not cfg:
        print("[info] 未配置 SMTP_* 环境变量，跳过邮件发送（周报已写入文件）。")
        return False

    subject = subject or config.report_subject()
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config.sender_email()
    msg["To"] = cfg["TO_EMAIL"]
    msg.set_content("本邮件为 HTML 格式，请使用支持 HTML 的客户端查看。")
    msg.add_alternative(html_body, subtype="html")

    host = cfg["SMTP_HOST"]
    port = int(cfg["SMTP_PORT"])
    user = cfg["SMTP_USER"]
    password = cfg["SMTP_PASS"]

    try:
        context = ssl.create_default_context()
        # 465 -> SMTPS（直接 SSL）；587/STARTTLS -> 先明文再升级
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(user, password)
                server.send_message(msg)
        print(f"[info] 邮件已发送至 {cfg['TO_EMAIL']}（主题: {subject}）")
        return True
    except Exception as e:
        print(f"[error] 邮件发送失败: {e}")
        return False
