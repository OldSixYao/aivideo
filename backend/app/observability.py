from __future__ import annotations

import logging
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SECRET_PATTERNS = (
    re.compile(r"(?i)(bearer\s+)[^\s]+"),
    re.compile(r"(?i)(api[_-]?key[=:]\s*)[^\s&,]+"),
)
_SIGNED_QUERY_KEYS = {"access_token", "api_key", "key", "signature", "sig", "token", "x-amz-signature"}


def redact_text(value: str) -> str:
    result = value
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub(r"\1[REDACTED]", result)
    return result


def redact_url(value: str) -> str:
    parts = urlsplit(value)
    if not parts.query:
        return value
    query = [(key, "[REDACTED]" if key.lower() in _SIGNED_QUERY_KEYS else item) for key, item in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {key: redact_text(str(value)) for key, value in record.args.items()}
            else:
                record.args = tuple(redact_text(str(value)) for value in record.args)
        return True


def configure_logging() -> None:
    root = logging.getLogger()
    if any(isinstance(item, RedactingFilter) for item in root.filters):
        return
    root.addFilter(RedactingFilter())

