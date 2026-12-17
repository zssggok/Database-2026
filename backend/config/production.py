# Trust only the local reverse proxy; Gunicorn binds to loopback.
from .settings import *  # noqa: F403
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
