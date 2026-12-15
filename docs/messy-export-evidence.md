# Messy Export Coverage Audit and Regression Evidence

Issue #14 audits the shared messy Export fixture and the regression suite against every messy-input item in the practical-exercise brief, adds the missing combined CLI end-to-end regression, adds the provided sample Export end-to-end test, and records the evidence for the submission package.

## Acceptance tests

- `tests/test_messy_export_audit.py::MessyExportAuditAcceptanceTests::test_messy_export_covers_every_brief_case_and_matches_expected_outcome`
- `tests/test_messy_export_audit.py::MessyExportAuditAcceptanceTests::test_sample_export_has_expected_end_to_end_output`

Both tests invoke the real CLI as a subprocess with a fixed As-of Date of `2026-11-30`, the shipped `config.json`, and an isolated temporary output directory. They parse the generated HTML semantically and assert manager tables, sorting, Stuck Reasons, Exceptions, Data Notes, Run Summary counts, links, output files, and the self-contained HTML contract.

The messy Export test also compares all three generated pages byte-for-byte with the recorded golden fixtures under `tests/fixtures/golden/`.

Run them with:

```bash
python -m unittest tests.test_messy_export_audit -v
```

## Brief coverage audit

The shared fixture `tests/fixtures/messy_export.csv` already contained the cases added by the earlier feature tickets. No fixture rows or production code needed to change. The audit maps every brief item to existing coverage:

| Brief / edge item | Coverage |
|---|---|
| Missing or blank fields (Hiring Manager, Status Date) | Messy fixture lines 27-29 and 34; asserted in the combined regression, `test_policy`, `test_html_contract`, and `test_cli`. |
| Dates in more than one format | Messy fixture uses ISO (`2026-11-29`), `D Mon YYYY` (`29 Nov 2026`), and US `M/D/YYYY` (`11/29/2026`); asserted in the combined regression and `test_ingest`. |
| Unusable dates | Messy fixture lines 7-10 cover future, day-first ambiguous, invalid calendar, and unsupported formats; asserted in Exceptions in the combined regression, `test_ingest`, and `test_policy`. |
| Exact Duplicates | Messy fixture lines 11/2 and 33/32; dropped line numbers reported in the combined regression, `test_policy`, and `test_html_contract`. |
| Conflicts | Messy fixture lines 12/13 and 36/37; both rows listed and excluded from manager lists in the combined regression and `test_policy`. |
| Same Candidate applying to two Job Titles | Mia Multi rows 14/15 (two stuck Applications); also sample Export multi-job rows; asserted in the combined regression and `test_policy`. |
| Reordered columns | Messy fixture header reorders required columns and includes surrounding whitespace; asserted end-to-end in the combined regression and `test_headers_and_extra_columns`. |
| Extra unknown column | `Preferred Contact` named once in the Run Summary and its values excluded from generated pages; asserted in the combined regression and `test_headers_and_extra_columns`. |
| Empty file | Zero-byte and whitespace-only Exports rejected with a plain-English error and no output in `test_cli::test_empty_header_only_and_malformed_row_exports`. |
| Header-only file | Succeeds with 0 rows, `index.html` only, and no manager pages in `test_cli::test_empty_header_only_and_malformed_row_exports`. |
| Malformed rows | Messy fixture lines 26 and 38 (wrong field count) reported as malformed Exceptions; unparseable quoted CSV rows covered in `test_cli`. |
| Unknown Statuses | Messy fixture lines 30 and 32; reported in Exceptions and excluded from manager pages in the combined regression and `test_policy`. |
| Threshold boundaries | Boundary Seven (7 days) not stuck and Boundary Eight (8 days) stuck in messy fixture lines 16/17; asserted in the combined regression and `test_policy`. |
| Status/score Data Notes | Messy fixture lines 19, 20, 21, and 35 cover both mismatch cases; asserted non-blocking on the Index in the combined regression, `test_policy`, and `test_headers_and_extra_columns`. |
| HTML-sensitive values | Messy fixture lines 31-38 cover quotes, ampersands, angle brackets, non-ASCII names, and a script-looking name; asserted escaped and inert in the combined regression and `test_html_contract`. |
| Large Export (10,000+ rows) | `test_large_export.py` exercises 50,000 rows through the CLI seam; timing evidence is in `docs/large-export-evidence.md`. |

## Recorded expected outcomes

Combined messy Export (`tests/fixtures/messy_export.csv`, As-of Date `2026-11-30`):

- 35 rows read; 20 Stuck Applications across 2 Hiring Managers (`Pat Manager` and `R&D <Manager> "Ölaf"`).
- 2 dropped Exact Duplicates, 2 Conflicts, 1 zero-stuck Hiring Manager (`Quinn Manager`).
- Exceptions: 2 Missing Hiring Manager, 2 Missing Status Date, 4 Invalid or Ambiguous Status Date, 2 Unknown Status, 2 Malformed Row.
- 4 Data Notes; ignored extra column: `Preferred Contact`.

Provided sample Export (`docs/practical-exercise-sample-export.csv`, As-of Date `2026-11-30`):

- 47 rows read; 20 Stuck Applications across 2 Hiring Managers (`Dana Wu` with 14 rows, `Mike Torres` with 6 rows).
- 1 dropped Exact Duplicate (line 47 duplicates line 5), 2 Conflicts (lines 6/48 and 24/25), 0 zero-stuck Hiring Managers.
- Exceptions: 10 Missing Hiring Manager, 5 Missing Status Date, 0 Invalid or Ambiguous Status Date, 0 Unknown Status, 0 Malformed Row.
- 10 Data Notes; ignored extra columns: None.

## Captured test output

Captured on Windows with Python 3.13.5:

```text
> python -m unittest tests.test_messy_export_audit -v
test_messy_export_covers_every_brief_case_and_matches_expected_outcome (tests.test_messy_export_audit.MessyExportAuditAcceptanceTests.test_messy_export_covers_every_brief_case_and_matches_expected_outcome) ... ok
test_sample_export_has_expected_end_to_end_output (tests.test_messy_export_audit.MessyExportAuditAcceptanceTests.test_sample_export_has_expected_end_to_end_output) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.294s

OK
```

Full regression suite:

```text
> python -m unittest discover -s tests -v
test_cli_golden_outputs_and_errors_unchanged_after_shared_generation_extraction (test_cli.CliAcceptanceTests.test_cli_golden_outputs_and_errors_unchanged_after_shared_generation_extraction) ... ok
test_empty_header_only_and_malformed_row_exports (test_cli.CliAcceptanceTests.test_empty_header_only_and_malformed_row_exports) ... ok
test_non_string_stuck_kind_is_a_plain_english_config_error (test_cli.CliAcceptanceTests.test_non_string_stuck_kind_is_a_plain_english_config_error) ... ok
test_safe_regeneration_foreign_files_and_collision_abort (test_cli.CliAcceptanceTests.test_safe_regeneration_foreign_files_and_collision_abort) ... ok
test_valid_export_generates_manager_pages_and_index (test_cli.CliAcceptanceTests.test_valid_export_generates_manager_pages_and_index) ... ok
test_config_and_out_overrides_are_used (test_config_contract.ConfigContractCliTests.test_config_and_out_overrides_are_used) ... ok
test_config_validation_and_as_of_date_precedence (test_config_contract.ConfigContractCliTests.test_config_validation_and_as_of_date_precedence) ... ok
test_default_config_and_output_paths_are_cwd_relative (test_config_contract.ConfigContractCliTests.test_default_config_and_output_paths_are_cwd_relative) ... ok
test_old_python_version_guard_exits_with_upgrade_message (test_config_contract.ConfigContractCliTests.test_old_python_version_guard_exits_with_upgrade_message) ... ok
test_shipped_default_config_encodes_locked_stuck_policy (test_config_contract.ConfigContractCliTests.test_shipped_default_config_encodes_locked_stuck_policy) ... ok
test_missing_or_duplicate_header_fails_without_output (test_headers_and_extra_columns.HeaderAndExtraColumnTests.test_missing_or_duplicate_header_fails_without_output) ... ok
test_reordered_headers_and_extra_column_are_accepted_and_named (test_headers_and_extra_columns.HeaderAndExtraColumnTests.test_reordered_headers_and_extra_column_are_accepted_and_named) ... ok
test_rendered_html_contract_and_escaping (test_html_contract.HtmlContractAcceptanceTests.test_rendered_html_contract_and_escaping) ... ok
test_rendering_seam_escapes_values_and_reports_foreign_files (test_html_contract.HtmlContractAcceptanceTests.test_rendering_seam_escapes_values_and_reports_foreign_files) ... ok
test_stale_tool_pages_are_removed_and_marker_text_in_foreign_html_is_safe (test_html_contract.HtmlContractAcceptanceTests.test_stale_tool_pages_are_removed_and_marker_text_in_foreign_html_is_safe) ... ok
test_extra_columns_are_trimmed_and_exact_duplicates_named_once (test_ingest.ExportIngestionTests.test_extra_columns_are_trimmed_and_exact_duplicates_named_once) ... ok
test_headers_match_ignoring_case_outer_whitespace_and_bom (test_ingest.ExportIngestionTests.test_headers_match_ignoring_case_outer_whitespace_and_bom) ... ok
test_line_numbers_use_record_start_line_across_blank_and_multiline_rows (test_ingest.ExportIngestionTests.test_line_numbers_use_record_start_line_across_blank_and_multiline_rows) ... ok
test_missing_and_duplicate_headers_are_all_named_without_fuzzy_matching (test_ingest.ExportIngestionTests.test_missing_and_duplicate_headers_are_all_named_without_fuzzy_matching) ... ok
test_status_date_formats_and_invalid_dates (test_ingest.ExportIngestionTests.test_status_date_formats_and_invalid_dates) ... ok
test_large_export_50000_rows_completes_with_expected_counts_and_timing (test_large_export.LargeExportAcceptanceTests.test_large_export_50000_rows_completes_with_expected_counts_and_timing) ... ok
test_messy_export_covers_every_brief_case_and_matches_expected_outcome (test_messy_export_audit.MessyExportAuditAcceptanceTests.test_messy_export_covers_every_brief_case_and_matches_expected_outcome) ... ok
test_sample_export_has_expected_end_to_end_output (test_messy_export_audit.MessyExportAuditAcceptanceTests.test_sample_export_has_expected_end_to_end_output) ... ok
test_missing_manager_dates_and_unknown_statuses_are_exceptions (test_policy.PolicyEvaluationAcceptanceTests.test_missing_manager_dates_and_unknown_statuses_are_exceptions) ... ok
test_stuck_rules_reasons_data_notes_zero_stuck_and_sorting (test_policy.PolicyEvaluationAcceptanceTests.test_stuck_rules_reasons_data_notes_zero_stuck_and_sorting) ... ok
test_index_groups_exceptions_with_details_and_summary_counts (test_policy.PolicyExceptionReportingTests.test_index_groups_exceptions_with_details_and_summary_counts) ... ok
test_managers_seen_only_on_exception_rows_are_zero_stuck (test_policy.PolicyExceptionReportingTests.test_managers_seen_only_on_exception_rows_are_zero_stuck) ... ok
test_row_can_appear_in_multiple_exception_categories (test_policy.PolicyExceptionReportingTests.test_row_can_appear_in_multiple_exception_categories) ... ok
test_application_identity_trims_and_compares_case_insensitively (test_policy.PolicyIdentityTests.test_application_identity_trims_and_compares_case_insensitively) ... ok
test_different_extra_column_values_make_same_application_a_conflict (test_policy.PolicyIdentityTests.test_different_extra_column_values_make_same_application_a_conflict) ... ok
test_exact_duplicates_conflicts_and_multi_job_applications (test_policy.PolicyIdentityTests.test_exact_duplicates_conflicts_and_multi_job_applications) ... ok
test_manager_seen_only_on_conflicting_application_is_not_zero_stuck (test_policy.PolicyIdentityTests.test_manager_seen_only_on_conflicting_application_is_not_zero_stuck) ... ok

----------------------------------------------------------------------
Ran 32 tests in 9.140s

OK

[large-export] 50000 rows completed with exit 0 in 0.86s
```
