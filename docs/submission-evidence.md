# Submission evidence

This evidence was captured on Windows with Python 3.13.5 against the final repository state. It covers the sample Export, the messy Export, a large Export through the CLI and web boundary, the CLI fallback, the Windows launcher, and the full local web browser workflow.

## Sample Export through the local web workflow

The browser workflow was captured from the real local server using Microsoft Edge. The screenshots below show the full path from the upload form to the generated Office Manager Index and a Hiring Manager Stuck List.

| Step | Screenshot |
|---|---|
| Start and upload form with effective As-of Date and optional override | ![Home form](submission-screenshots/01-home.png) |
| Results view after uploading the sample Export with override `2026-11-30` | ![Results view](submission-screenshots/02-results.png) |
| Office Manager Index opened through the results link | ![Office Manager Index](submission-screenshots/03-index.png) |
| Dana Wu Stuck List opened through the Index link | ![Dana Wu Stuck List](submission-screenshots/04-manager.png) |

The same workflow was driven through real HTTP requests against a server launched by `start_app.bat --no-browser --port 0`. Captured output:

```text
[sample] launcher: Stuck Report web app running at http://127.0.0.1:52922/
[sample] GET / -> 200; has export input: True; has as_of override: True; effective: 2026-12-16
[sample] POST /generate -> 200; As-of Date: 2026-11-30
[sample] Rows read: 47
[sample] Exact Duplicates dropped: 1
[sample] Conflicts: 2
[sample] Missing Hiring Manager Exceptions: 10
[sample] Missing Status Date Exceptions: 5
[sample] Invalid or Ambiguous Status Date Exceptions: 0
[sample] Unknown Status Exceptions: 0
[sample] Malformed Row Exceptions: 0
[sample] Stuck Applications: 20
[sample] Hiring Manager pages generated: 2
[sample] Data Notes: 10
[sample] Ignored extra columns: None
[sample] links: /output/2026-11-30/dana-wu.html, /output/2026-11-30/index.html, /output/2026-11-30/mike-torres.html
[sample] GET /output/2026-11-30/dana-wu.html -> 200; title=Stuck List - Dana Wu; marker=True; no_external=True; copy_button=True
[sample] GET /output/2026-11-30/index.html -> 200; title=Office Manager Index; marker=True; no_external=True; copy_button=False
[sample] GET /output/2026-11-30/mike-torres.html -> 200; title=Stuck List - Mike Torres; marker=True; no_external=True; copy_button=True
```

## Messy Export through the local web workflow

The messy Export `tests/fixtures/messy_export.csv` was uploaded through the same real HTTP boundary with override `2026-11-30`. It succeeded and reported every Exception, Data Note, and ignored extra column.

```text
[messy] launcher: Stuck Report web app running at http://127.0.0.1:52928/
[messy] GET / -> 200; has export input: True; has as_of override: True; effective: 2026-12-16
[messy] POST /generate -> 200; As-of Date: 2026-11-30
[messy] Rows read: 35
[messy] Exact Duplicates dropped: 2
[messy] Conflicts: 2
[messy] Missing Hiring Manager Exceptions: 2
[messy] Missing Status Date Exceptions: 2
[messy] Invalid or Ambiguous Status Date Exceptions: 4
[messy] Unknown Status Exceptions: 2
[messy] Malformed Row Exceptions: 2
[messy] Stuck Applications: 20
[messy] Hiring Manager pages generated: 2
[messy] Data Notes: 4
[messy] Ignored extra columns: Preferred Contact
[messy] links: /output/2026-11-30/index.html, /output/2026-11-30/pat-manager.html, /output/2026-11-30/r-d-manager-olaf.html
[messy] GET /output/2026-11-30/index.html -> 200; title=Office Manager Index; marker=True; no_external=True; copy_button=False
[messy] GET /output/2026-11-30/pat-manager.html -> 200; title=Stuck List - Pat Manager; marker=True; no_external=True; copy_button=True
[messy] GET /output/2026-11-30/r-d-manager-olaf.html -> 200; title=Stuck List - R&D <Manager> "Ölaf"; marker=True; no_external=True; copy_button=True
```

The existing messy Export audit covers every brief case and records the expected counts and full suite run in [messy-export-evidence.md](messy-export-evidence.md).

## Copy Stuck List button browser check

The Copy Stuck List button was clicked with a real mouse event in Microsoft Edge on the generated Dana Wu page. The page exposed both rich HTML and plain text on the clipboard and logged no page errors.

```text
button text: Copy Stuck List
status text: Copied the Stuck List table.
clipboard types: text/plain, text/html
clipboard text starts: Stuck Applications for Dana Wu, ordered longest stuck first; applications with unknown days appear last.
page errors: 0
```

## CLI fallback

Sample Export, matching the README fallback command:

```text
> python -m stuck_report docs/practical-exercise-sample-export.csv --as-of 2026-11-30
Processed 47 rows: 20 Stuck Applications across 2 Hiring Managers.
Wrote 2 Hiring Manager page(s) and index: output\2026-11-30\index.html
```

Messy Export through the CLI with a temporary output directory:

```text
> python -m stuck_report tests/fixtures/messy_export.csv --as-of 2026-11-30 --out %TEMP%\stuck-messy-evidence
Processed 35 rows: 20 Stuck Applications across 2 Hiring Managers.
Wrote 2 Hiring Manager page(s) and index: C:\Users\NONAME\AppData\Local\Temp\stuck-messy-evidence\2026-11-30\index.html
```

## Large Export evidence

The large Export is a deterministic 50,000-row CSV exercised through the real CLI subprocess and through the real HTTP/web boundary. The timings below are single wall-clock observations from this machine, including process startup and report writing. They show that the runs completed and produced the expected counts; they are not a tuned performance benchmark.

```text
> python -m unittest tests.test_large_export -v
[large-export] 50000 rows completed with exit 0 in 1.02s
test_large_export_50000_rows_completes_with_expected_counts_and_timing ... ok
Ran 1 test in 1.486s
OK
```

```text
> python -m unittest tests.test_web.WebBoundaryHardeningAcceptanceTests.test_web_server_loopback_static_containment_privacy_and_large_upload tests.test_web.WebExportVariantTests.test_large_export_upload_through_web_completes_successfully -v
[web-large-export] 50000 rows uploaded and processed in 0.93s
[web-large-export] 10000 rows uploaded and processed in 0.21s
Ran 2 tests in 4.182s
OK
```

More detail and fixture counts are in [large-export-evidence.md](large-export-evidence.md).

## Windows launcher

`start_app.bat` changes to the repository folder, finds `py -3` or `python`, and runs `stuck_report.web` with any passed flags. Captured launch and HTTP check:

```text
STARTUP: Stuck Report web app running at http://127.0.0.1:52771/
GET / status: 200 len: 8217 has form: True as-of override: True
```

The HTTP/web evidence above also starts the server through `start_app.bat --no-browser --port 0`.

## Full test suite

Command:

```text
python -m unittest discover -s tests -v
```

Captured final output:

```text
[large-export] 50000 rows completed with exit 0 in 0.99s

[web-large-export] 50000 rows uploaded and processed in 0.97s

[web-large-export] 10000 rows uploaded and processed in 0.21s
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
test_readme_web_quickstart_and_cli_fallback (test_readme.ReadmeQuickstartTests.test_readme_web_quickstart_and_cli_fallback) ... ok
test_start_app_bat_starts_local_web_app (test_submission_package.SubmissionPackageTests.test_start_app_bat_starts_local_web_app) ... ok
test_submission_package_contains_required_artifacts_and_links (test_submission_package.SubmissionPackageTests.test_submission_package_contains_required_artifacts_and_links) ... ok
test_rendering_seam_emits_accessible_print_ready_pages (test_ui_ux_redesign.UiUxRedesignAcceptanceTests.test_rendering_seam_emits_accessible_print_ready_pages) ... ok
test_ui_ux_redesign_preserves_web_contract_and_accessibility (test_ui_ux_redesign.UiUxRedesignAcceptanceTests.test_ui_ux_redesign_preserves_web_contract_and_accessibility) ... ok
test_web_server_loopback_static_containment_privacy_and_large_upload (test_web.WebBoundaryHardeningAcceptanceTests.test_web_server_loopback_static_containment_privacy_and_large_upload) ... ok
test_header_only_zero_row_upload_succeeds_with_index_link_and_no_manager_links (test_web.WebExportVariantTests.test_header_only_zero_row_upload_succeeds_with_index_link_and_no_manager_links) ... ok
test_large_export_upload_through_web_completes_successfully (test_web.WebExportVariantTests.test_large_export_upload_through_web_completes_successfully) ... ok
test_messy_export_succeeds_with_exceptions_and_data_notes_reachable_through_index (test_web.WebExportVariantTests.test_messy_export_succeeds_with_exceptions_and_data_notes_reachable_through_index) ... ok
test_as_of_date_override_is_used_and_matches_cli_output (test_web.WebGenerateAcceptanceTests.test_as_of_date_override_is_used_and_matches_cli_output) ... ok
test_blank_override_falls_back_to_config_as_of_date (test_web.WebGenerateAcceptanceTests.test_blank_override_falls_back_to_config_as_of_date) ... ok
test_web_upload_generates_results_with_summary_and_links (test_web.WebGenerateAcceptanceTests.test_web_upload_generates_results_with_summary_and_links) ... ok
test_home_page_defaults_effective_as_of_date_to_local_run_date (test_web.WebHomeTests.test_home_page_defaults_effective_as_of_date_to_local_run_date) ... ok
test_home_page_shows_upload_form_effective_as_of_date_and_no_scripts (test_web.WebHomeTests.test_home_page_shows_upload_form_effective_as_of_date_and_no_scripts) ... ok
test_main_opens_browser_on_ephemeral_loopback_url (test_web.WebLaunchTests.test_main_opens_browser_on_ephemeral_loopback_url) ... ok
test_one_command_no_browser_launch_serves_on_ephemeral_loopback_port (test_web.WebLaunchTests.test_one_command_no_browser_launch_serves_on_ephemeral_loopback_port) ... ok
test_port_bind_failure_and_network_host_flag_fail_cleanly (test_web.WebLaunchTests.test_port_bind_failure_and_network_host_flag_fail_cleanly) ... ok
test_server_binds_only_to_loopback (test_web.WebLaunchTests.test_server_binds_only_to_loopback) ... ok
test_output_route_serves_only_generated_html_inside_date_folder (test_web.WebOutputServingTests.test_output_route_serves_only_generated_html_inside_date_folder) ... ok
test_web_validation_errors_as_of_override_and_messy_zero_row_results (test_web.WebValidationAsOfDateAcceptanceTests.test_web_validation_errors_as_of_override_and_messy_zero_row_results) ... ok
test_blocking_validation_failures_return_400_without_traceback_or_output_changes (test_web.WebValidationTests.test_blocking_validation_failures_return_400_without_traceback_or_output_changes) ... ok
test_invalid_config_shows_plain_error_on_home_and_generate_without_output (test_web.WebValidationTests.test_invalid_config_shows_plain_error_on_home_and_generate_without_output) ... ok

----------------------------------------------------------------------
Ran 54 tests in 22.679s

OK
```
