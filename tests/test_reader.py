import unittest
from datetime import date
from reader import merge, votes


class Reader(unittest.TestCase):
    def test_limits_and_privacy(self):
        good = dict(title='Source', publisher='DUBAWA', url='https://dubawa.org/check', published='2026-12-15')
        rows = [good, dict(good, helpful=100), dict(good, url='https://dubawa.org.evil.test/'),dict(good, url='https://dubawa.org/old',published='2025-01-01')]
        index = merge(rows, date(2026,12,18))
        self.assertEqual(list(index.values()), [good])
        issue = dict(title='[Useful] '+good['url'],state='open',number=3, reactions={'+1':4},body='private')
        votes([issue,dict(issue,number=1),dict(issue,number=4,reactions={'+1':2}),dict(issue,locked=True,reactions={'+1':99}),dict(issue,state='closed',reactions={'+1':90}),dict(issue,pull_request={},reactions={'+1':9})],index)
        self.assertEqual(index[good['url']],dict(good,thread=1,helpful=4))
