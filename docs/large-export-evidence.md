# Large-Export Evidence

Issue #12 requires a synthetic 50,000-row Export tested through the real CLI seam with deterministic expected counts and timing evidence.

## Test

`tests/test_large_export.py::LargeExportAcceptanceTests::test_large_export_50000_rows_completes_with_expected_counts_and_timing`

Run it with:

```bash
python -m unittest tests.test_large_export -v
```

The test writes the generated CSV into a temporary directory, invokes `python -m stuck_report` as a subprocess against `config.json` with `--as-of 2026-11-30`, asserts the exit status, generated files, summary counts, and records elapsed wall-clock time in its output. It asserts that elapsed time is positive but does not impose a brittle upper bound.

## Fixture-generation approach

`_write_export` writes a deterministic CSV with the standard seven-column header and exactly 50,000 data rows generated in memory by `_build_large_export_rows`. Counts are constructed by explicit groups rather than computed from the tool's own output:

| Group | Rows | Outcome |
|---|---:|---|
| Stuck statuses across 10 managers | 20,000 | 20,000 Stuck Applications |
| Fresh `New candidate` at the 7-day boundary + `Rejected` | 11,500 | Not stuck; Manager Zero remains zero-stuck |
| Data Note rows | 4,000 | 4,000 Data Notes (2,000 immediate blank-score + 2,000 early-score) |
| Exact duplicate copies of earlier rows | 3,000 | 3,000 dropped Exact Duplicates |
| Two-row conflicting Applications | 3,000 | 1,500 Conflicts |
| Blank Hiring Manager rows | 2,000 | 2,000 Missing Hiring Manager Exceptions |
| Missing Status Date rows | 2,500 | 2,500 Missing Status Date Exceptions; 1,500 immediate-stuck |
| Invalid Status Date rows | 2,000 | 2,000 Invalid or Ambiguous Status Date Exceptions; 1,000 immediate-stuck |
| Unknown Status rows | 2,000 | 2,000 Unknown Status Exceptions |
| **Total** | **50,000** | |

Resulting expected summary highlights: 50,000 rows read, 24,500 Stuck Applications, 10 Hiring Manager pages generated, 1 zero-stuck Hiring Manager, and the Exception/Data Note counts above.

## Captured timing output

Captured on Windows with Python 3.13.5:

```text
test_large_export_50000_rows_completes_with_expected_counts_and_timing (tests.test_large_export.LargeExportAcceptanceTests.test_large_export_50000_rows_completes_with_expected_counts_and_timing) ... ok

----------------------------------------------------------------------
Ran 1 test in 1.154s

OK

[large-export] 50000 rows completed with exit 0 in 0.80s
```
