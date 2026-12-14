"""Validation rules for long URLs and custom aliases."""

import re
from urllib.parse import urlparse

_ALIAS_RE = re.compile(r"[A-Za-z0-9_-]{3,30}")
_RESERVED_ALIASES = frozenset({"api", "admin", "stats"})
_SCHEMES = frozenset({"http", "https"})


class UrlPolicy:
    """Decides which URLs and aliases the service accepts."""

    def __init__(self, blocked_domains=None, max_length=2048):
        self.blocked_domains = [d.lower() for d in (blocked_domains or [])]
        self.max_length = max_length

    def clean_url(self, url):
        """Return the stripped URL or raise ValueError explaining the rejection."""
        url = url.strip()
        if not url:
            raise ValueError("empty url")
        if len(url) > self.max_length:
            raise ValueError("url too long")
        parsed = urlparse(url)
        if parsed.scheme not in _SCHEMES:
            raise ValueError("unsupported scheme")
        host = (parsed.hostname or "").lower()
        if not host or "." not in host:
            raise ValueError("invalid host")
        if self.is_blocked(host):
            raise ValueError("blocked domain")
        return url

    def is_blocked(self, host):
        """True when host is a blocked domain or one of its subdomains."""
        return any(
            host == blocked or host.endswith("." + blocked)
            for blocked in self.blocked_domains
        )

    @staticmethod
    def check_alias(alias):
        """Raise ValueError unless alias is well-formed and not reserved."""
        if not _ALIAS_RE.fullmatch(alias):
            raise ValueError("invalid alias")
        if alias.lower() in _RESERVED_ALIASES:
            raise ValueError("reserved alias")
