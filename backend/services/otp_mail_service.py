
import os
import ssl
import smtplib

from email.message import EmailMessage

from backend.config import env_bool, env_int


class OTPMailError(RuntimeError):
    pass


def send_otp_email(email, code, purpose, ttl_minutes):

    host = os.getenv(
        "SMTP_HOST", ""
    ).strip()

    port = env_int(
        "SMTP_PORT", 587, 1, 65535
    )

    username = os.getenv(
        "SMTP_USERNAME", ""
    ).strip()

    password = os.getenv(
        "SMTP_PASSWORD", ""
    )

    from_email = os.getenv(
        "SMTP_FROM_EMAIL", ""
    ).strip() or username

    use_tls = env_bool(
        "SMTP_USE_TLS", True
    )

    use_ssl = env_bool(
        "SMTP_USE_SSL", False
    )

    # Only Gmail SMTP with STARTTLS is allowed.

    if (
        host != "smtp.gmail.com"
        or port != 587
        or not use_tls
        or use_ssl
        or not username.lower().endswith("@gmail.com")
        or not password
        or from_email.lower() != username.lower()
    ):
        raise OTPMailError(
            "Invalid Gmail SMTP configuration."
        )

    if purpose == "register":

        subject = (
            "WebGIS Quảng Trị - Xác minh Gmail"
        )

        action = (
            "xác minh địa chỉ Gmail đăng ký tài khoản"
        )

    elif purpose == "password_reset":

        subject = (
            "WebGIS Quảng Trị - Khôi phục mật khẩu"
        )

        action = "khôi phục mật khẩu tài khoản"

    else:

        raise ValueError(
            "Invalid OTP purpose."
        )

    message = EmailMessage()

    message["Subject"] = subject
    message["From"] = from_email
    message["To"] = email

    message.set_content(
        f"""Xin chào,

Bạn vừa yêu cầu {action}
trên hệ thống WebGIS Quảng Trị.

Mã xác thực OTP của bạn là:

{code}

Mã có hiệu lực tối đa {ttl_minutes} phút kể từ khi tạo.

Vui lòng không chia sẻ mã OTP với bất kỳ ai.

Nếu bạn không thực hiện yêu cầu này,
hãy bỏ qua email.

Trân trọng,
HỆ THỐNG WEBGIS QUẢNG TRỊ
"""
    )

    message.add_alternative(
        f"""
<!DOCTYPE html>
<html lang="vi">
<body style="
    margin:0;
    padding:24px;
    background:#f1f5f9;
    font-family:Arial,sans-serif;
    color:#1e293b;
">

<div style="
    max-width:560px;
    margin:auto;
    background:white;
    border-radius:12px;
    overflow:hidden;
">

    <div style="
        background:#065f46;
        padding:24px;
        color:white;
        text-align:center;
    ">
        <h2 style="margin:0;">
            WEBGIS QUẢNG TRỊ
        </h2>

        <p>
            Hệ thống phân tích biến động khí hậu
            và giám sát khô hạn
        </p>
    </div>

    <div style="padding:28px;">

        <h2>Mã xác thực OTP</h2>

        <p>Xin chào,</p>

        <p>
            Bạn vừa yêu cầu {action}
            trên hệ thống WebGIS Quảng Trị.
        </p>

        <div style="
            background:#ecfdf5;
            border:1px solid #a7f3d0;
            border-radius:8px;
            padding:22px;
            text-align:center;
            font-size:36px;
            font-weight:bold;
            letter-spacing:8px;
            color:#065f46;
        ">
            {code}
        </div>

        <p>
            Mã có hiệu lực tối đa
            <strong>{ttl_minutes} phút</strong>
            kể từ khi tạo.
        </p>

        <p>
            Không chia sẻ mã OTP với bất kỳ ai.
        </p>

        <p>
            Nếu bạn không thực hiện yêu cầu này,
            hãy bỏ qua email.
        </p>

        <hr style="
            border:0;
            border-top:1px solid #e2e8f0;
        ">

        <p style="
            font-size:13px;
            color:#64748b;
        ">
            Đây là email tự động từ WebGIS Quảng Trị.
            Vui lòng không trả lời email này.
        </p>

    </div>

</div>

</body>
</html>
""",
        subtype="html",
    )

    context = ssl.create_default_context()

    try:

        with smtplib.SMTP(
            host,
            port,
            timeout=20,
        ) as smtp:

            smtp.ehlo()

            smtp.starttls(
                context=context
            )

            smtp.ehlo()

            smtp.login(
                username,
                password,
            )

            refused = smtp.send_message(message)

            if refused:
                raise OTPMailError(
                    "SMTP recipient rejected."
                )

    except (OSError, smtplib.SMTPException):

        # Do not expose credentials or email contents.

        raise OTPMailError(
            "Unable to send OTP email."
        ) from None
