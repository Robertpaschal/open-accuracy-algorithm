# Open Accuracy Algorithm

An MIT-licensed Python verifier for the Open Accuracy Ledger. Check how a score was calculated, reproduce direct comparisons and propose a correction. Runs offline with Python 3.11+ and no runtime dependencies.

**Scope of 1.2.0** — The direct checker covers 53 resident population figures from one US Census release. It abstains outside a narrow sentence format. A disagreement about a figure cannot establish a writer’s intent. The package does not fetch news, authenticate sources or run a hosted model.

## Try a comparison

From a clean checkout, run this in Python.

```python
from open_accuracy_algorithm.primary import compare_claim

claim = "The 2020 U.S. Census recorded a resident population of 39,538,224 in California on April 1, 2020."
check = compare_claim(claim, "FACTUAL_CLAIM")
if check:
    print(check["result"], check["source"]["count"], check["source"]["url"])
else:
    print("Outside coverage")
```

The deliberately altered example differs from the recorded count by one. Inspect [Table 2](https://www2.census.gov/programs-surveys/decennial/2020/data/apportionment/apportionment-2020-table02.pdf) for the 50 states, Washington, DC and Puerto Rico. The [national record](https://www.census.gov/newsroom/press-releases/2021/2020-census-apportionment-results.html) includes DC and excludes Puerto Rico. Publication date was April 26, 2021. The reference date was April 1, 2020.

## Install and audit

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
open-accuracy-verify /path/to/authorized-snapshot.json
```

Supply your own authorized export matching the algorithm version. No real articles or database are distributed here. Exit status 0 means the calculations matched, 1 indicates discrepancies and 2 indicates unreadable input. An internally consistent snapshot can still contain false claims or biased selection.

## How ranking works

- [Consensus](open_accuracy_algorithm/consensus.py) aggregates model votes. Votes and citations alone never qualify a profile for a rank.
- [Scoring](open_accuracy_algorithm/scoring.py) uses 55% resolved accuracy, 25% correction integrity and 20% headline fidelity. When nothing is resolved the provisional calculation uses 55% correction integrity and 45% headline fidelity.
- [Direct evidence](open_accuracy_algorithm/primary.py) compares only complete, supported factual sentences. A changed date, approximation, opinion or unsupported place results in abstention.
- [Eligibility](open_accuracy_algorithm/ranking.py) requires 20 distinct releases across five articles. Repeated facts, sample data or any unsupported resolved verdict block ranking. These experimental minimums have not been calibrated against a representative corpus. All 53 figures come from one release, so no profile qualifies today.
- [Reproduction](open_accuracy_algorithm/reproduce.py) checks the supplied hashes, comparisons, votes, scores and rankings. It cannot establish the completeness of the historical record.

## Contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md) to propose evidence, challenge a calculation or add a regression test. Run the tests with `python -m pip install '.[dev]'` and `python -m pytest`. The [MIT license](LICENSE) covers the code. Refer to the original publishers for source material.

## Seeker reader index

The iPhone reader uses `v2/catalog.json`. Each refresh combines publisher RSS headlines with the previous successful edition, retaining up to 350 links dated within 90 days. A missing report does not disprove a claim. Newsroom rankings are separate.

For reader recommendations, open an issue with the title `[Useful] ` followed by the exact indexed report URL. Add a thumbs-up to an existing thread to recommend it. Only public reports belong here. Do not post private text. The next scheduled build inspects the most recent 500 open issues. It ignores pull requests and locked threads, keeps the highest thumbs-up count per URL (oldest thread wins a tie), and never sums duplicates. Only the thread number and count are published alongside the report. Reactions can be manipulated and measure perceived usefulness only. They never affect factual assessments. Close an abusive thread to remove it at the next refresh.
