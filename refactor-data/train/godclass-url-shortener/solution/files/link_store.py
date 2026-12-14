"""In-memory link storage with JSON (de)serialisation."""

import json
from dataclasses import dataclass, field

_FORMAT_VERSION = 2


@dataclass
class Link:
    """A short code, its target URL and its recorded (day, source) clicks."""

    code: str
    url: str
    clicks: list = field(default_factory=list)


class LinkStore:
    """Links keyed by code, kept in creation order."""

    def __init__(self):
        self._links = {}

    def __len__(self):
        return len(self._links)

    def all(self):
        """Return every link in creation order."""
        return list(self._links.values())

    def has(self, code):
        """True when code is in use."""
        return code in self._links

    def get(self, code):
        """Return the link for code or raise KeyError."""
        return self._links[code]

    def code_for_url(self, url):
        """Return the oldest code pointing at url, or None."""
        matches = (link.code for link in self._links.values() if link.url == url)
        return next(matches, None)

    def add(self, link):
        """Store a new link."""
        self._links[link.code] = link

    def remove(self, code):
        """Delete code; True when it existed."""
        return self._links.pop(code, None) is not None

    def replace_all(self, links):
        """Swap the stored links for the given ones."""
        self._links = {link.code: link for link in links}


def dump_links(links, counter):
    """Serialise links and the code counter to the current JSON format."""
    data = {
        "version": _FORMAT_VERSION,
        "counter": counter,
        "links": [
            {
                "code": link.code,
                "url": link.url,
                "clicks": [list(click) for click in link.clicks],
            }
            for link in links
        ],
    }
    return json.dumps(data, sort_keys=True)


def _parse_v1(data):
    links = [Link(code, url) for code, url in data["links"].items()]
    return links, len(links)


def _parse_v2(data):
    links = [
        Link(item["code"], item["url"], [tuple(click) for click in item["clicks"]])
        for item in data["links"]
    ]
    return links, data["counter"]


_PARSERS = {1: _parse_v1, 2: _parse_v2}


def load_links(text):
    """Return (links, counter) from JSON in format version 1 or 2."""
    data = json.loads(text)
    version = data.get("version", 1)
    if version not in _PARSERS:
        raise ValueError("unsupported version %r" % version)
    return _PARSERS[version](data)
