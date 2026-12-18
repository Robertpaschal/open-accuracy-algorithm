"""Publish the Seeker investigation index without changing the original client schema."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, build_opener
from urllib.parse import urlsplit
import json

from catalog import NoRedirect, SOURCES, parse

EXTRA = {
    "FactCheckHub": "https://factcheckhub.com/feed/",
    "Factly": "https://factly.in/category/fact-check/feed/",
    "PolitiFact": "https://www.politifact.com/rss/factchecks/",
    "Snopes": "https://www.snopes.com/fact-check/feed/",
    "BOOM": "https://www.boomlive.in/rss/fact-check",
}
ORIGIN = 'https://robertpaschal.github.io/open-accuracy-algorithm/'
API = 'https://api.github.com/repos/Robertpaschal/open-accuracy-algorithm/issues'
SOURCES.update(EXTRA)


def read(url, limit=4_000_000):
    request = Request(url, headers={"User-Agent": "Seeker/1.1 (+https://github.com/Robertpaschal/open-accuracy-algorithm)"})
    with build_opener(NoRedirect).open(request, timeout=14) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Too large')
        return data


def fetch(pair):
    name, url = pair
    try:
        rows = list(parse(read(url), name))
        print(name, len(rows))
        return rows
    except Exception as exc:
        print(name, type(exc).__name__)
        return []


def votes(issues, index):
    # Only attach a number and reaction count to a known report. No issue prose or identities.
    for issue in issues:
        if 'pull_request' in issue or issue.get('locked') or issue.get('state') != 'open':
            continue
        title = issue.get('title', '')
        if not title.startswith('[Useful] '):
            continue
        row = index.get(title[9:].strip())
        n = issue.get('number')
        score = issue.get('reactions', {}).get('+1', 0)
        if not row or type(n) is not int or n <= 0 or type(score) is not int or score < 0:
            continue
        if (score, -n) > (row.get('helpful', -1), -row.get('thread', 0)):
            row.update(thread=n, helpful=score)


def merge(rows, today):
    index = {}
    for r in rows:
        try:
            when = date.fromisoformat(r['published'])
            host = urlsplit(SOURCES[r['publisher']]).hostname.removeprefix('www.')
            url = urlsplit(r['url'])
            if (not today - timedelta(days=90) <= when <= today or
                    url.scheme != 'https' or url.netloc not in (host, 'www.' + host)
                    or '\\' in r['url'] or len(r['url']) > 1500 or not 0 < len(r['title']) <= 350):
                continue
            index[r['url']] = {k:r[k] for k in ('title','url','publisher','published')}
        except (KeyError, TypeError, ValueError):
            continue
    return index


def main():
    base = json.loads(Path('site/v1/catalog.json').read_text())
    try:
        past = json.loads(read(ORIGIN+'v2/catalog.json'))['articles']
    except Exception:
        past = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        extra = list(pool.map(fetch, EXTRA.items()))
    today = datetime.now(timezone.utc).date()
    index = merge([*past, *base['articles'], *(r for group in extra for r in group)], today)
    issues = []
    try:
        for page in range(1, 6):
            group = json.loads(read(API+f'?state=open&per_page=100&page={page}'))
            if not isinstance(group, list):
                raise ValueError()
            issues.extend(group)
            if len(group) < 100:
                break
        votes(issues, index)
        base['votes_available'] = True
    except Exception:
        base['votes_available'] = False
    base['articles'] = sorted(index.values(), key=lambda a:a['published'], reverse=True)[:350]
    if not base['articles']:
        raise SystemExit('No eligible reports')
    print('Seeker index',len(base['articles']), 'reader votes available',base['votes_available'])
    dest = Path('site/v2/catalog.json')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(base,ensure_ascii=False))


if __name__ == '__main__':
    main()
