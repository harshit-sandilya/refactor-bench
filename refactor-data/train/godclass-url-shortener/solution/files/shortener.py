"""URL shortener service facade over storage, validation, codes and analytics."""

import click_stats
from link_store import Link, LinkStore, dump_links, load_links
from short_codes import CodeSequence
from url_policy import UrlPolicy


class ShortenerService:
    """Public entry point: shorten, expand, track clicks, persist."""

    def __init__(
        self, base_url="https://sho.rt", blocked_domains=None, max_length=2048
    ):
        self.base_url = base_url.rstrip("/")
        self.policy = UrlPolicy(blocked_domains, max_length)
        self.store = LinkStore()
        self.codes = CodeSequence()

    def _short_url(self, code):
        return self.base_url + "/" + code

    def shorten(self, url, alias=None):
        """Return the short URL for url, creating a link when needed."""
        url = self.policy.clean_url(url)
        if alias is None:
            existing = self.store.code_for_url(url)
            if existing is not None:
                return self._short_url(existing)
            code = self.codes.next_code(self.store.has)
        else:
            self.policy.check_alias(alias)
            if self.store.has(alias):
                raise ValueError("alias taken")
            code = alias
        self.store.add(Link(code, url))
        return self._short_url(code)

    def expand(self, code):
        """Return the long URL behind code (KeyError if unknown)."""
        return self.store.get(code).url

    def record_click(self, code, referrer=None, day="unknown"):
        """Record a click on code and return its total click count."""
        link = self.store.get(code)
        link.clicks.append((day, click_stats.click_source(referrer)))
        return len(link.clicks)

    def delete(self, code):
        """Remove code; True when it existed."""
        return self.store.remove(code)

    def stats(self, code):
        """Return click analytics for code (KeyError if unknown)."""
        return click_stats.link_stats(self.store.get(code))

    def top_links(self, limit=3):
        """Return [(code, clicks)] for the most clicked links."""
        return click_stats.top_links(self.store.all(), limit)

    def export_json(self):
        """Serialise all links and the code counter to JSON."""
        return dump_links(self.store.all(), self.codes.counter)

    def import_json(self, text):
        """Replace all links with those in text; return how many were loaded."""
        links, counter = load_links(text)
        self.store.replace_all(links)
        self.codes.counter = counter
        return len(links)

    def report(self):
        """Return one line per link: short URL, target and click count."""
        return "".join(
            "%s -> %s (%d clicks)\n"
            % (self._short_url(link.code), link.url, len(link.clicks))
            for link in self.store.all()
        )

    def __len__(self):
        return len(self.store)
