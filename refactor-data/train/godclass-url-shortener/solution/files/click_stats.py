"""Click attribution and analytics over stored links."""

from collections import Counter
from urllib.parse import urlparse


def click_source(referrer):
    """Return the referrer's host without "www.", or "direct" when unknown."""
    host = urlparse(referrer).hostname if referrer else None
    if not host:
        return "direct"
    host = host.lower()
    return host[4:] if host.startswith("www.") else host


def link_stats(link):
    """Return the stats dict (url, clicks, sources, by_day, top_source)."""
    sources = dict(Counter(source for _, source in link.clicks))
    per_day = Counter(day for day, _ in link.clicks)
    top_source = None
    if sources:
        top_source = min(sources.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return {
        "url": link.url,
        "clicks": len(link.clicks),
        "sources": sources,
        "by_day": sorted(per_day.items()),
        "top_source": top_source,
    }


def top_links(links, limit):
    """Return [(code, clicks)] most clicked first; ties keep creation order."""
    ranked = sorted(links, key=lambda link: -len(link.clicks))
    return [(link.code, len(link.clicks)) for link in ranked[:limit]]
