import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent

# A local file must never overwrite a secret injected by the deployment platform.
load_dotenv(
    BACKEND_DIR / ".env",
    override=False,
)


def env_bool(name, default=False):
    value = os.getenv(name)

    if value is None:
        return default

    if value.strip().lower() not in {
        "true",
        "false",
        "1",
        "0",
        "yes",
        "no",
    }:
        raise RuntimeError(
            f"{name} phải là true hoặc false."
        )

    return value.strip().lower() in {
        "true",
        "1",
        "yes",
    }


def env_int(name, default, minimum, maximum):
    try:
        value = int(
            os.getenv(name, str(default))
        )
    except ValueError as exc:
        raise RuntimeError(
            f"{name} phải là số nguyên."
        ) from exc

    if not minimum <= value <= maximum:
        raise RuntimeError(
            f"{name} phải từ {minimum} đến {maximum}."
        )

    return value


def validate_origin(
    value,
    *,
    production=False,
    name="FRONTEND_URL",
):
    try:
        url = urlsplit(value)

        valid = (
            url.scheme in {"https", "http"}
            and bool(url.hostname)
            and not url.username
            and not url.password
            and url.path in {"", "/"}
            and not url.query
            and not url.fragment
            and url.port != 0
        )
    except ValueError:
        valid = False

    if not valid or (
        production and url.scheme != "https"
    ):
        raise RuntimeError(
            f"{name} phải là origin hợp lệ; "
            "production bắt buộc HTTPS."
        )

    return value.rstrip("/")


def get_config():
    production = env_bool(
        "PRODUCTION",
        False,
    )

    database_url = os.getenv(
        "DATABASE_URL",
        "",
    ).strip()

    jwt_secret = os.getenv(
        "JWT_SECRET_KEY",
        "",
    ).strip()

    if not database_url.startswith(
        "postgresql+psycopg://"
    ):
        raise RuntimeError(
            "DATABASE_URL phải sử dụng PostgreSQL "
            "với driver psycopg."
        )

    if (
        len(jwt_secret) < 32
        or jwt_secret.startswith("REPLACE_WITH_")
    ):
        raise RuntimeError(
            "JWT_SECRET_KEY chưa được cấu hình an toàn."
        )

    origins = [
        validate_origin(
            origin.strip(),
            production=production,
            name="CORS_ORIGINS",
        )
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173",
        ).split(",")
        if origin.strip()
    ]

    frontend_url = validate_origin(
        os.getenv(
            "FRONTEND_URL",
            "http://127.0.0.1:5173",
        ).strip(),
        production=production,
    )

    if frontend_url not in origins:
        raise RuntimeError(
            "FRONTEND_URL phải có trong CORS_ORIGINS."
        )

    rate_storage = os.getenv(
        "RATELIMIT_STORAGE_URI",
        "memory://",
    ).strip()

    if production and not rate_storage.startswith(
        (
            "redis://",
            "rediss://",
            "redis+unix://",
        )
    ):
        raise RuntimeError(
            "Production cần RATELIMIT_STORAGE_URI "
            "trỏ tới Redis dùng chung."
        )

    smtp_ssl = env_bool(
        "SMTP_USE_SSL",
        False,
    )

    smtp_starttls = env_bool(
        "SMTP_USE_TLS",
        True,
    )

    if smtp_ssl == smtp_starttls:
        raise RuntimeError(
            "Bật đúng một trong "
            "SMTP_USE_SSL hoặc SMTP_USE_TLS."
        )

    smtp_host = os.getenv(
        "SMTP_HOST",
        "",
    ).strip()

    smtp_username = os.getenv(
        "SMTP_USERNAME",
        "",
    ).strip()

    smtp_password = os.getenv(
        "SMTP_PASSWORD",
        "",
    )

    if bool(smtp_username) != bool(smtp_password):
        raise RuntimeError(
            "SMTP_USERNAME và SMTP_PASSWORD "
            "phải được cấu hình cùng nhau."
        )

    return {
        "PRODUCTION": production,

        "TRUSTED_PROXY_COUNT": env_int(
            "TRUSTED_PROXY_COUNT",
            0,
            0,
            2,
        ),

        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,

        "SQLALCHEMY_ENGINE_OPTIONS": {
            "pool_pre_ping": True,
        },

        "JWT_SECRET_KEY": jwt_secret,

        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(
            minutes=env_int(
                "JWT_ACCESS_MINUTES",
                60,
                5,
                1440,
            )
        ),

        "JWT_TOKEN_LOCATION": ["headers"],
        "JWT_ERROR_MESSAGE_KEY": "message",

        "CORS_ORIGINS": origins,
        "FRONTEND_URL": frontend_url,

        "MAX_CONTENT_LENGTH": 1024 * 1024,
        "MAX_FORM_MEMORY_SIZE": 262144,

        "RATELIMIT_STORAGE_URI": rate_storage,
        "RATELIMIT_HEADERS_ENABLED": True,
        "RATELIMIT_SWALLOW_ERRORS": False,

        "PASSWORD_RESET_TTL_MINUTES": env_int(
            "PASSWORD_RESET_TTL_MINUTES",
            20,
            5,
            60,
        ),

        "PASSWORD_RESET_GLOBAL_LIMIT": "60 per hour",

        "SMTP_HOST": smtp_host,

        "SMTP_PORT": env_int(
            "SMTP_PORT",
            465 if smtp_ssl else 587,
            1,
            65535,
        ),

        "SMTP_USERNAME": smtp_username,
        "SMTP_PASSWORD": smtp_password,

        "SMTP_FROM_EMAIL": os.getenv(
            "SMTP_FROM_EMAIL",
            "",
        ).strip(),

        "SMTP_USE_SSL": smtp_ssl,
        "SMTP_USE_TLS": smtp_starttls,
        "SMTP_TIMEOUT_SECONDS": 10,

        "GEMINI_API_KEY": os.getenv(
            "GEMINI_API_KEY",
            "",
        ).strip(),

        "GEMINI_MODEL": os.getenv(
            "GEMINI_MODEL",
            "gemini-3.8-flash",
        ).strip(),
    }