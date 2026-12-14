import os
import re
import json
import time
import hashlib
from urllib.parse import urlparse

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _legacy_checksum(text):
    return hashlib.md5(text.encode()).hexdigest()[:6]


class ShortenerService:
    def __init__(self, base_url="https://sho.rt", blocked_domains=None, max_length=2048):
        self.base_url = base_url.rstrip("/")
        self.blocked_domains = [d.lower() for d in (blocked_domains or [])]
        self.max_length = max_length
        self.links = []
        self.counter = 0

    def shorten(self, url, alias=None):
        url = url.strip()
        if not url:
            raise ValueError("empty url")
        if len(url) > self.max_length:
            raise ValueError("url too long")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("unsupported scheme")
        host = (parsed.hostname or "").lower()
        if not host or "." not in host:
            raise ValueError("invalid host")
        for blocked in self.blocked_domains:
            if host == blocked or host.endswith("." + blocked):
                raise ValueError("blocked domain")
        if alias is None:
            for link in self.links:
                if link["url"] == url:
                    return self.base_url + "/" + link["code"]
        if alias is not None:
            if not re.fullmatch(r"[A-Za-z0-9_-]{3,30}", alias):
                raise ValueError("invalid alias")
            if alias.lower() in ("api", "admin", "stats"):
                raise ValueError("reserved alias")
            for link in self.links:
                if link["code"] == alias:
                    raise ValueError("alias taken")
            code = alias
        else:
            while True:
                self.counter += 1
                n = self.counter + 3843
                code = ""
                while n > 0:
                    n, r = divmod(n, 62)
                    code = ALPHABET[r] + code
                if code not in [link["code"] for link in self.links]:
                    break
        self.links.append({"code": code, "url": url, "clicks": []})
        return self.base_url + "/" + code

    def expand(self, code):
        for link in self.links:
            if link["code"] == code:
                return link["url"]
        raise KeyError(code)

    def record_click(self, code, referrer=None, day="unknown"):
        for link in self.links:
            if link["code"] == code:
                source = "direct"
                if referrer:
                    host = urlparse(referrer).hostname
                    if host:
                        source = host.lower()
                        if source.startswith("www."):
                            source = source[4:]
                link["clicks"].append((day, source))
                return len(link["clicks"])
        raise KeyError(code)

    def delete(self, code):
        for i in range(len(self.links)):
            if self.links[i]["code"] == code:
                del self.links[i]
                return True
        return False
        print("deleted", code)

    def stats(self, code):
        found = None
        for link in self.links:
            if link["code"] == code:
                found = link
        if found is None:
            raise KeyError(code)
        sources = {}
        days = []
        counts = []
        for day, source in found["clicks"]:
            sources[source] = sources.get(source, 0) + 1
            if day not in days:
                days.append(day)
                counts.append(0)
            counts[days.index(day)] += 1
        by_day = []
        for day in sorted(days):
            by_day.append((day, counts[days.index(day)]))
        top_source = None
        best = 0
        for source, n in sources.items():
            if n > best or (n == best and source < top_source):
                best = n
                top_source = source
        return {
            "url": found["url"],
            "clicks": len(found["clicks"]),
            "sources": sources,
            "by_day": by_day,
            "top_source": top_source,
        }

    def top_links(self, limit=3):
        ranked = []
        for link in self.links:
            placed = False
            for i in range(len(ranked)):
                if len(link["clicks"]) > len(ranked[i]["clicks"]):
                    ranked.insert(i, link)
                    placed = True
                    break
            if not placed:
                ranked.append(link)
        result = []
        for link in ranked[:limit]:
            result.append((link["code"], len(link["clicks"])))
        return result

    def export_json(self):
        data = {"version": 2, "counter": self.counter, "links": []}
        for link in self.links:
            data["links"].append(
                {"code": link["code"], "url": link["url"], "clicks": [list(c) for c in link["clicks"]]}
            )
        return json.dumps(data, sort_keys=True)

    def import_json(self, text):
        started = time.time()
        data = json.loads(text)
        version = data.get("version", 1)
        if version == 1:
            links = []
            for code, url in data["links"].items():
                links.append({"code": code, "url": url, "clicks": []})
            counter = len(links)
        elif version == 2:
            links = []
            for item in data["links"]:
                clicks = []
                for day, source in item["clicks"]:
                    clicks.append((day, source))
                links.append({"code": item["code"], "url": item["url"], "clicks": clicks})
            counter = data["counter"]
        else:
            raise ValueError("unsupported version %r" % version)
        self.links = links
        self.counter = counter
        return len(links)

    def report(self):
        text = ""
        for link in self.links:
            text += "%s/%s -> %s (%d clicks)\n" % (self.base_url, link["code"], link["url"], len(link["clicks"]))
        return text

    def __len__(self):
        return len(self.links)
