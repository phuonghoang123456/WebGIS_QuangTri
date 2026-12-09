from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


db = SQLAlchemy()
jwt = JWTManager()

# Read RATELIMIT_STORAGE_URI from app configuration. Production requires a shared
# Redis store so limits remain effective across processes and restarts.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
)