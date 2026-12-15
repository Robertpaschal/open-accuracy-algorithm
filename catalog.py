"""Build a read-only public directory from publisher-provided RSS metadata."""
import html
import json
import socket
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit
from open_accuracy_algorithm.primary import census_records

SOURCES = {
    "DUBAWA": "https://dubawa.org/feed/",
    "FactCheck.org": "https://www.factcheck.org/feed/",
    "Africa Check": "https://africacheck.org/feed",
    "Full Fact": "https://fullfact.org/feed/",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def parse(data, publisher):
    if len(data) > 4_000_000 or b'<!DOCTYPE' in data.upper():
        raise ValueError("Unusable feed")
    root = ET.fromstring(data)
    host = urlsplit(SOURCES[publisher]).hostname.removeprefix("www.")
    for item in root.findall("./channel/item")[:40]:
        title = " ".join(html.unescape(item.findtext("title") or "").split())
        url = (item.findtext("link") or "").strip()
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.netloc not in {host, "www." + host}
                or "\\" in url or not title or len(title) > 350 or len(url) > 1500):
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            continue
        yield dict(title=title, url=url, publisher=publisher, published=date.date().isoformat())


def main():
    articles = {}
    opener = urllib.request.build_opener(NoRedirect)
    for publisher, url in SOURCES.items():
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "OpenAccuracyLedger/1.0 (+https://github.com/Robertpaschal/open-accuracy-algorithm)"})
            with opener.open(request, timeout=10) as response:
                rows = list(parse(response.read(4_000_001), publisher))
            articles.update({r["url"]: r for r in rows})
            print(publisher, len(rows), "links")
        except (OSError, ValueError, ET.ParseError, socket.timeout) as exc:
            print(publisher, "unavailable", str(exc)[:120])
    if not articles:
        raise SystemExit("No feeds available. Preserve the previous deployment.")
    payload = dict(schema=1, generated=datetime.now(timezone.utc).isoformat(),
                   articles=sorted(articles.values(), key=lambda r:r["published"], reverse=True),
                   records=[asdict(row) for row in census_records()])
    folder = Path("site/v1")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "catalog.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
