# UI/UX Redesign Evidence

Issue #21 redesigns the local web app views and generated Office Manager Index and Hiring Manager Stuck List pages with a "daylight dispatch ledger" visual direction for a 60-person home services company. Report behavior, routes, filenames, policy wording, data rules, safe regeneration, and self-contained HTML constraints are unchanged.

## Design direction

The visual system lives in `stuck_report/ui.py` and is shared by the web app and generated pages so both stay self-contained with inline CSS and system-resident fonts only.

- **Palette:** Ink `#17252F`, cool paper `#F4F7F6`, white paper surfaces `#FFFFFF`, deep teal actions `#0E5A6B`, signal amber `#F4B942` paired with Ink text, berry error accent `#9E2F3C`, pale teal surfaces `#E3EEEC`, ruled borders `#C7D6D3`.
- **Typography:** headings use `Trebuchet MS`, `Avenir Next`, `Segoe UI`, sans-serif; body and UI use `Segoe UI`, `Avenir Next`, `Helvetica Neue`, Arial, sans-serif. Scale: 32px page title, 24px section title, 20px fieldset/group title, 16px body, 14px table/help text (24px/20px on narrow screens). Body line height is 1.5 and prose is capped at 70ch. Days and counts use tabular numerals.
- **Spacing:** layout spacing uses a 4/8/12/16/24/32 rhythm; 44px minimum targets cover form controls, buttons, and Index manager links.
- **Layout:** left-aligned dispatch-ledger structure with a pale-teal utility strip carrying the product name, a local-only privacy cue, and the effective As-of Date. Form fields sit in two ruled fieldsets with one deep-teal Generate button. Results lead with one deep-teal "Open Office Manager Index" action and a compact Run Summary band. The Index uses ruled ledger sections with a berry-ruled Exceptions group and a separate teal-accented Data Notes block. Manager pages read like a work-order sheet: compact title block, clear longest-stuck-first caption, and the table as the hero.
- **Amber use:** reserved for keyboard focus rings and the Days Stuck urgency column (header key strip and pale-amber day cells). Every status also has text, icons are not required, and color is never the only signal.
- **Scope discipline:** web-only form/button CSS is embedded only in web pages; generated report pages carry shared report CSS plus print styles only on Hiring Manager pages.
- **Review pass against generic defaults:** no cream-and-terracotta palette, near-black acid accent, floating SaaS card kit, uniform soft shadows, gradient washes, tracked all-caps eyebrows, monospace data labels, or numbered markers. During the screenshot review the duplicate local-only footer paragraph on the Home view was removed; the utility strip already carries the privacy cue and the form help copy explains the local output folder.

## Manual browser review

Screenshots were captured from the real local web server and generated pages in Microsoft Edge using the Chrome DevTools Protocol at a 1280px desktop viewport and a true 390px narrow viewport (the headless browser's minimum window width was overridden with device metrics).

| View | Desktop | Narrow (390px) |
|---|---|---|
| Upload / Home | ![Home desktop](ui-ux-screenshots/home-desktop.png) | ![Home narrow](ui-ux-screenshots/home-narrow.png) |
| Results | ![Results desktop](ui-ux-screenshots/results-desktop.png) | ![Results narrow](ui-ux-screenshots/results-narrow.png) |
| Validation error | ![Validation desktop](ui-ux-screenshots/validation-desktop.png) | ![Validation narrow](ui-ux-screenshots/validation-narrow.png) |
| Office Manager Index | ![Index desktop](ui-ux-screenshots/index-desktop.png) | ![Index narrow](ui-ux-screenshots/index-narrow.png) |
| Hiring Manager Stuck List | ![Manager desktop](ui-ux-screenshots/manager-desktop.png) | ![Manager narrow](ui-ux-screenshots/manager-narrow.png) |

### Responsive and keyboard checks

- At 390px the Home, Results, Validation, and Index views fit the viewport without horizontal page scroll; the utility strip stacks and the Generate button spans the form width.
- The Hiring Manager table is wrapped in a keyboard-focusable scroller. Measured at 390px: viewport `scrollWidth` 390, scroller client width 356, scroller scroll width 920, `tabindex="0"`, `role="region"`, and `aria-label="Stuck Applications for Pat Manager"`. Wide Index data tables use the same focusable scroller; the compact summary table is not an extra tab stop.
- Real keyboard Tab navigation on the Home view moves through the file input, As-of Date override field, and Generate button. Each focused control shows a 3px amber outline with a 2px Ink box-shadow (computed `outline-style: solid`, `outline-color: rgb(244, 185, 66)`, `box-shadow: rgb(23, 37, 47) 0px 0px 0px 2px`).
- All views expose `<header>` and `<main>` landmarks; forms use `<fieldset>`, `<legend>`, real `<label for>` associations, and helper text wired with `aria-describedby`; validation errors use `role="alert"`, `aria-labelledby`, and error `aria-describedby` links on the inputs and form; tables use `<caption>`, `<th scope="col">`, and `<th scope="row">`.

### Print-preview check

The Manager page print preview was rendered with print media emulation and `Page.printToPDF` (PDF produced successfully, 112 KB in the review run). Only Manager pages ship the print stylesheet; it hides the privacy cue and copy hint, removes screen shell padding, repeats table headers via `thead { display: table-header-group; }`, prevents rows splitting with `break-inside: avoid; page-break-inside: avoid;`, and fits the table to the page.

![Manager print preview](ui-ux-screenshots/manager-print-preview.png)

### Gmail / Outlook copy-paste check

The rendered Pat Manager table was selected and copied through the browser clipboard. The clipboard exposed both `text/plain` and `text/html` flavors; the HTML flavor was 37,069 characters and contained the `<table>` with inline borders, inline cell backgrounds, and header `scope` attributes. The table uses simple rows and cells with no merged cells, images, scripts, external stylesheets, or external links, and every cell carries its own border/padding/background style so the table remains readable when mail clients discard class attributes and the internal `<style>` block.

To simulate a mail-client paste, the clipboard HTML was stripped of class attributes and rendered in a blank document with no `<style>` block. The inline styles alone keep the table borders, header band, alternating rows, amber Days Stuck column, and blank score cells readable:

![Manager table pasted with inline styles only](ui-ux-screenshots/manager-pasted-inline-only.png)

No live Gmail or Outlook account was available in this local environment; the check above verifies the clipboard payload and inline-style fallback that those clients consume.

## Acceptance test

`tests/test_ui_ux_redesign.py` adds:

- `test_ui_ux_redesign_preserves_web_contract_and_accessibility` at the real HTTP/web boundary (Seam 5): Home form labels, effective As-of Date, privacy cue, responsive/focus CSS, sample and messy generation, results links, Index Exceptions/Data Notes separation, Manager columns/order/unknown days/blank score/action copy, print CSS, validation error `role="alert"` with unchanged output and no traceback.
- `test_rendering_seam_emits_accessible_print_ready_pages` at the HTML rendering seam: semantic shell, captions, scopes, keyboard scroller, print styles, and Exceptions grouping for directly rendered pages.

The existing HTTP/web, CLI, and seam suites remain unchanged and pass. Golden fixtures under `tests/fixtures/golden/` were refreshed to the redesigned HTML; the semantic output contract assertions in those tests were not changed.

## Captured final test output

Command:

```text
python -m unittest discover -s tests -v
```

Result: 51 tests ran, all passed. The new acceptance tests and key existing suites are included in the run below.

```text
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
Ran 51 tests in 20.901s

OK

[large-export] 50000 rows completed with exit 0 in 1.06s

[web-large-export] 50000 rows uploaded and processed in 0.90s

[web-large-export] 10000 rows uploaded and processed in 0.20s
```
