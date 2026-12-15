# Contributing

Thanks for helping keep bad data out of good pipelines.

## Report a wrong verdict

The most useful bug report is a **small CSV plus its rules JSON** showing a
row that should pass but fails (or the reverse). Anonymize real customer data
before posting.

## Develop

```bash
git clone https://github.com/Jacksonx01/sheetguard.git
cd sheetguard
pip install -e .
python -m unittest discover -s tests -v
```

No third-party dependencies, and please keep it that way: the standard
library is a feature. Python 3.9+ must keep working.

## Pull requests

- One change per PR, with a test that fails before and passes after.
- New rule types need a README table entry in both languages.
- Keep the CLI flags and exit codes backward compatible.
- Update `CHANGELOG.md` under "Unreleased".
