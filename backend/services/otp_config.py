
import os
from dataclasses import dataclass

from backend.config import env_int


@dataclass(frozen=True)
class OTPConfig:

    length: int
    ttl_minutes: int
    resend_seconds: int
    max_attempts: int
    max_sends_per_hour: int
    secret_key: str


def get_otp_config():

    secret_key = os.getenv(
        "OTP_SECRET_KEY", ""
    ).strip()

    if (
        len(secret_key) < 32
        or secret_key.startswith("REPLACE_")
        or secret_key.startswith("YOUR_")
    ):
        raise RuntimeError(
            "OTP_SECRET_KEY is missing or invalid."
        )

    return OTPConfig(

        length=env_int(
            "OTP_LENGTH", 6, 6, 6
        ),

        ttl_minutes=env_int(
            "OTP_TTL_MINUTES", 5, 1, 10
        ),

        resend_seconds=env_int(
            "OTP_RESEND_SECONDS", 60, 30, 300
        ),

        max_attempts=env_int(
            "OTP_MAX_ATTEMPTS", 5, 1, 5
        ),

        max_sends_per_hour=env_int(
            "OTP_MAX_SENDS_PER_HOUR", 5, 1, 5
        ),

        secret_key=secret_key,
    )
