# Contributing evidence and corrections

Use a [public issue](https://github.com/Robertpaschal/open-accuracy-algorithm/issues/new/choose) to flag a reproducible error or propose a primary record. Issues and comments are public. Never post a private article, personal data, credentials, signed URL, ledger export or unredacted correction draft. Use a synthetic example when necessary.

## Evidence standard

1. Link the original public publisher and identify the page or table. Give publication and reference dates, geography, units and any important exclusions.
2. Explain what the code does and what the record supports. Include a minimal example that others can reproduce.
3. For a new adapter, preserve the record ID and a shared release ID for related rows. Document retrieval date, rights to quote, normalized excerpt and digest. Test matches, conflicts, ambiguity, changed dates, negation and out-of-scope cases. Preserve prior versions.
4. Keep runtime dependencies at zero. Add tests and document changes to eligibility. Popularity, reactions and duplicate submissions carry no weight.

## Editorial decisions

The public issue tracker supports evidence discussion. It does not accept private appeals or change scores automatically. Two independent reviewers should disclose conflicts, check provenance and document a rationale. A change requires a reviewed pull request, passing tests and a versioned audit trail. Do not overwrite a historical judgment.

For an authorized export and a local appeal draft, run `python -m open_accuracy_algorithm.appeals snapshot.json appeal.json`. The checker binds a draft to the original claim, run and verdict. Add `--decision decision.json` to validate a separate decision containing the returned appeal_sha256, outcome (upheld, correct or inconclusive), two distinct reviewers, resolved_on (ISO date) and rationale. See [the validator](open_accuracy_algorithm/appeals.py) for the exact schema. The validator cannot authenticate the reviewers or verify their independence.
