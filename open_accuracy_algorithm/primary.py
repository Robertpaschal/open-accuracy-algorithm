"""Versioned, offline comparison against the Census Bureau's 2020 resident count."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from typing import Literal

CENSUS_URL = "https://www.census.gov/newsroom/press-releases/2021/2020-census-apportionment-results.html"
PASSAGE = (
    "the 2020 Census shows the resident population of the United States "
    "on April 1, 2020, was 331,449,281."
)
_NUMBER = r"(?:[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3}|[1-9][0-9]{0,11}|0)"
_SUBJECT = (
    r"(?:the resident population of the United States|"
    r"the (?:United States|U\.S\.|US) resident population)"
)
_CLAIM = re.compile(
    rf"(?:(?:the 2020 Census shows )?{_SUBJECT} on April 1, 2020,? was |"
    rf"on April 1, 2020, {_SUBJECT} was )(?P<count>{_NUMBER})(?: people)?\.?",
    re.IGNORECASE | re.ASCII,
)


@dataclass(frozen=True)
class SourceRecord:
    record_id: str
    publisher: str
    url: str
    published_on: str
    retrieved_on: str
    passage: str
    passage_sha256: str
    count: int
    area: str = "United States"
    release_id: str = "us-census-2020-apportionment"


@dataclass(frozen=True)
class Comparison:
    result: Literal["matches", "conflicts"]
    claimed_count: int
    source: SourceRecord


def _count(sentence: str) -> int | None:
    match = _CLAIM.fullmatch(" ".join(sentence.split()))
    return int(match["count"].replace(",", "")) if match else None


def census_record() -> SourceRecord:
    count = _count(PASSAGE)
    if count is None:
        raise ValueError("Unsupported Census record format")
    return SourceRecord(
        record_id="us-census-residents-2020-v1",
        publisher="U.S. Census Bureau",
        url=CENSUS_URL,
        published_on="2021-04-26",
        retrieved_on="2026-12-12",
        passage=PASSAGE,
        passage_sha256=hashlib.sha256(PASSAGE.encode("utf-8")).hexdigest(),
        count=count,
    )


TABLE_URL = "https://www2.census.gov/programs-surveys/decennial/2020/data/apportionment/apportionment-2020-table02.pdf"
# Table 2. Resident population on April 1. Exclude totals to prevent double counting.
_AREAS = {
    "Alabama": 5_024_279,
    "Alaska": 733_391,
    "Arizona": 7_151_502,
    "Arkansas": 3_011_524,
    "California": 39_538_223,
    "Colorado": 5_773_714,
    "Connecticut": 3_605_944,
    "Delaware": 989_948,
    "District of Columbia": 689_545,
    "Florida": 21_538_187,
    "Georgia": 10_711_908,
    "Hawaii": 1_455_271,
    "Idaho": 1_839_106,
    "Illinois": 12_812_508,
    "Indiana": 6_785_528,
    "Iowa": 3_190_369,
    "Kansas": 2_937_880,
    "Kentucky": 4_505_836,
    "Louisiana": 4_657_757,
    "Maine": 1_362_359,
    "Maryland": 6_177_224,
    "Massachusetts": 7_029_917,
    "Michigan": 10_077_331,
    "Minnesota": 5_706_494,
    "Mississippi": 2_961_279,
    "Missouri": 6_154_913,
    "Montana": 1_084_225,
    "Nebraska": 1_961_504,
    "Nevada": 3_104_614,
    "New Hampshire": 1_377_529,
    "New Jersey": 9_288_994,
    "New Mexico": 2_117_522,
    "New York": 20_201_249,
    "North Carolina": 10_439_388,
    "North Dakota": 779_094,
    "Ohio": 11_799_448,
    "Oklahoma": 3_959_353,
    "Oregon": 4_237_256,
    "Pennsylvania": 13_002_700,
    "Rhode Island": 1_097_379,
    "South Carolina": 5_118_425,
    "South Dakota": 886_667,
    "Tennessee": 6_910_840,
    "Texas": 29_145_505,
    "Utah": 3_271_616,
    "Vermont": 643_077,
    "Virginia": 8_631_393,
    "Washington": 7_705_281,
    "West Virginia": 1_793_716,
    "Wisconsin": 5_893_718,
    "Wyoming": 576_851,
    "Puerto Rico": 3_285_874,
}
_LOCAL = re.compile(
    rf"The 2020 (?:U\.S\.|US) Census recorded a resident population of (?P<count>{_NUMBER}) "
    r"in (?P<area>[a-z ]+) on April 1, 2020\.?",
    re.IGNORECASE | re.ASCII,
)


def _local_record(area: str, count: int) -> SourceRecord:
    row = f"{area} {count:,}"
    return SourceRecord(
        record_id="us-census-residents-2020-" + area.lower().replace(" ", "-") + "-v1",
        publisher="U.S. Census Bureau", url=TABLE_URL, published_on="2021-04-26",
        retrieved_on="2026-12-12", passage=row, count=count, area=area,
        passage_sha256=hashlib.sha256(row.encode()).hexdigest(),
    )


_BY_AREA = {name.lower(): _local_record(name, count) for name, count in _AREAS.items()}


def census_records() -> tuple[SourceRecord, ...]:
    return (census_record(), *_BY_AREA.values())


def compare_claim(text: str, claim_type: str) -> dict | None:
    """Abstain unless the complete sentence specifies this exact quantity and date."""
    if claim_type != "FACTUAL_CLAIM":
        return None
    count = _count(text)
    if count is None:
        match = _LOCAL.fullmatch(" ".join(text.split()))
        if not match:
            return None
        source = _BY_AREA.get(match["area"].lower())
        if source is None:
            return None
        count = int(match["count"].replace(",", ""))
    else:
        source = census_record()
    return asdict(Comparison("matches" if count == source.count else "conflicts", count, source))
