# Definition of Done

Running definition for the weekly stuck-candidates tool. It holds the questions we would ask the customer, their answers, and the decisions and assumptions that follow from them. Implementation details belong in the spec once written.

## Stuck policy

| Status | Stuck trigger | Suggested Next Action |
|---|---|---|
| `New candidate` | More than 7 days in status | Contact candidate and send assessment, or close if no longer active |
| `Send Assessment` | More than 7 days in status | Remind candidate to complete assessment; close if unresponsive |
| `Assessment Completed` | Immediately | Call candidate to schedule interview |
| `Interview Requested` | Immediately | Follow up on the interview invitation and help them book |
| `Interview Scheduled` | More than 7 days in status | Confirm the interview took place and update the status |
| `Offer Sent` | More than 7 days in status | Follow up on the offer and update the status |
| `Rejected` | Never | — |
| Unknown / other | Never guess | Office Manager reviews and classifies the row |

## Output format and rationale

V1 output is self-contained HTML:

- One HTML file per Hiring Manager, containing inline CSS, simple tables, a Copy Stuck List button with one small inline script, and no external files, so the Office Manager can open it in a browser and copy-paste the list into Gmail or Outlook with readable formatting intact.
- One `index.html` for the Office Manager, linking to each Hiring Manager page and showing the Run Summary and Exceptions: dropped Exact Duplicates, Conflicts, ambiguous dates, unknown statuses, rows with no Hiring Manager, missing Status Dates, ignored extra columns, and status/score data notes.

HTML is the main output because the Office Manager's job is to review data problems and paste each manager's list into an email. A self-contained page opens offline in any browser, needs no installation, and keeps a readable table structure when copied into Gmail or Outlook. Email-client-specific `.eml` drafts add OS/mail-client variability, while separate plain-text drafts lose the tabular presentation and still require copy-paste. The trade-off is that HTML is not itself an email: the Office Manager still copies each manager table into a message. Plain-text email drafts are deferred to the "what I would build next" write-up, not built in v1.

## Web UI decisions

The primary interface is now a local web app; the CLI remains a supported internal and fallback entry point.

- One command starts a localhost-only server and opens the browser.
- The Office Manager uploads one CSV Export, sees the effective As-of Date with an optional override, uses the default JSON policy config, and clicks Generate.
- The results view shows the Run Summary, blocking validation errors in plain English, and links to `index.html` and each generated Hiring Manager page.
- The web app uses the same core logic, config contract, HTML output contract, Exceptions/Data Notes behavior, and safe regeneration rules as the CLI. Generated Index and manager pages keep their existing self-contained HTML contract.
- Python 3.9+ standard library only; no third-party packages, hosting, authentication, database, or external assets.
- Candidate data stays local to the machine. Uploaded Exports are processed locally and are not persisted beyond the generated output files; there is no upload storage or external transmission.
- Acceptance tests exercise a real HTTP/web boundary, while the existing CLI boundary and seam tests continue to pass.

## Decisions and assumptions

1. **Never change or drop data silently.** Every adjustment or unresolved data problem (dropped exact duplicates, conflicts, ambiguous dates, unknown statuses, missing Hiring Manager, missing Status Date, ignored extra columns) must be reported in the output, not merely handled internally.
2. **Policy is configuration.** The stale threshold, immediate-stuck statuses, status-to-action mapping, and As-of Date are documented, easy-to-change config—not hardcoded.
3. **`Interview Scheduled` remains a stale-stuck status** after 7 days. The export has no interview-date column, so the tool cannot distinguish a future interview from an overdue status. Explain this reasoning in the write-up.
4. **The weekly Export is a full snapshot** of all open Applications. Each weekly file is processed independently.
5. **One row is the current snapshot of one Application**, identified by email address + Job Title. A Candidate is identified by email address.
6. **Exact Duplicates are dropped and reported.** Same-Application Conflicts are flagged for the Office Manager; the tool does not silently choose the latest or furthest-progressed row.
7. **Multiple jobs are separate Applications.** Progress or rejection on one Application does not affect another. Different email addresses are treated as different Candidates.
8. **Status is authoritative over Assessment Score.** Score mismatches are reported to the Office Manager as data notes and never change stuck eligibility.
9. **`Assessment Completed` and `Interview Requested` are immediate-stuck.** There is no grace period under the current configuration.
10. **Days stuck are calendar days** elapsed from Status Date to the As-of Date. The stale threshold triggers strictly above 7 days (8+ elapsed days). The As-of Date is configurable and defaults to the run date.
11. **Status Date means the date the Application entered its current Status.**
12. **Missing Hiring Manager is never inferred from Job Title** unless the customer supplies an explicit mapping. Unresolved missing-manager Applications go to the Office Manager's Exception list.
13. **Missing Status Date is never replaced with zero or the run date.** Immediate-stuck Applications still appear on the Hiring Manager's Stuck List with days marked unknown; Applications whose stuckness depends on age go to the Office Manager's Exception list.
14. **Dates are parsed as ISO `YYYY-MM-DD`, `D Mon YYYY`, or US `M/D/YYYY`.** Ambiguous or invalid dates are flagged and never guessed. Standardizing exports on ISO dates is a recommended follow-up with the customer.
15. **Unknown Statuses go to the Office Manager's Exception list**, never guessed into a stuck category.
16. **Suggested Next Actions are written for the Hiring Manager** receiving the Stuck List.
17. **No manager-to-email mapping was supplied.** Manager names come from the Export; email addressing is not assumed unless a mapping is added later.
18. **V1 produces self-contained HTML.** One HTML file per Hiring Manager (inline CSS, simple tables, one inline Copy Stuck List script, no external files) plus one `index.html` for the Office Manager containing links to manager pages, the Run Summary, and the Exceptions list. The Index and web UI pages have no JavaScript. Plain-text output is not built in v1; list it under next steps in the write-up.
19. **Hiring Manager tables show** Candidate, Email, Job Title, Status, why stuck, days stuck (or "unknown"), Suggested Next Action, and Assessment Score (blank when missing). Rows are sorted longest stuck first as specified in decision 29.
20. **Assessment Score is displayed in the Hiring Manager table**, left blank when missing, even though it never changes Status or stuck eligibility.
21. **Office Manager-facing Exceptions cover** dropped Exact Duplicates, Conflicts, ambiguous dates, unknown statuses, rows with no Hiring Manager, missing Status Dates, ignored extra columns, and status/score data notes. They stay out of the manager-facing tables.
22. **Large Exports are processed in memory with linear-time algorithms** and no artificial row cap. Verify with a synthetic 10,000+ row test (target 50,000 rows) and record timing evidence.
23. **Unknown or extra columns are accepted.** They are excluded from stuck logic and manager pages, and reported by name in the Office Manager Run Summary.
24. **Columns are matched by header name, not position.** Required header names match case-insensitively after trimming outer whitespace and BOM; fuzzy synonyms are not accepted. A missing or duplicated required header stops the run with a plain-English error, non-zero exit, and no partial output.
25. **Empty file behavior is split.** A file with no CSV header is an invalid Export: plain-English error, non-zero exit, no output files. A valid header-only file is a successful zero-row week: exit 0, Run Summary states 0 Applications, and no manager pages are generated.
26. **Stack is Python 3.9+ with no third-party dependencies and a JSON config file.** The CLI reads `config.json` by default with a `--config` override. The README puts the Python 3.9+ requirement at the top, and the tool fails with a clear startup message on older versions. JSON keys are documented in the README because JSON has no comments.
27. **Outputs live in `output/<as-of-date>/` by default**, with the base output directory overridable via `--out`. The folder contains `index.html` and one HTML page per Hiring Manager with at least one Stuck Application.
28. **Regeneration only deletes files the tool itself created** (the index and manager pages); any other files in the date folder are left untouched. If the folder contains files the tool did not create, the Run Summary names them.
29. **Sorting is deterministic:** known days stuck descending, rows with unknown days last, then Candidate name and Job Title alphabetically (case-insensitive).
30. **Manager pages are generated only for Hiring Managers with at least one Stuck Application.** `index.html` lists zero-stuck managers under "No stuck candidates this week" so the Office Manager can see they were checked.
31. **Status/score mismatch data notes cover two cases:** `Assessment Completed` with a blank Assessment Score, and any Assessment Score present while Status is `New candidate` or `Send Assessment`. These appear as non-blocking Data Notes on `index.html` and never change Status or stuck eligibility.
32. **The local web app is the primary interface.** The CLI remains supported as an internal and fallback entry point, with its existing behavior, flags, output, and tests preserved.
33. **One command starts a localhost-only web server and opens the browser.** The Office Manager uploads one CSV Export, sees the effective As-of Date with an optional override, uses the default JSON policy config, and clicks Generate to reach a results view with the Run Summary, validation errors, and links to `index.html` and each generated manager page.
34. **The web boundary preserves core behavior.** It reuses the shared report-generation path so policy, config, date parsing, Exceptions, Data Notes, HTML output, regeneration safety, and collision handling stay identical between web and CLI.
35. **Candidate data stays local.** The server binds loopback only; there is no hosting, authentication, database, external asset, upload persistence, or external transmission. Uploaded data is processed locally into the configured output directory.
36. **Testing adds a real HTTP/web boundary** while keeping all existing CLI boundary and seam tests passing unchanged.

## Questions we would have asked the customer

### 1. What is the population of the Monday export?

- **Question:** Does the export contain every open application every week, or only candidates who applied or changed status last week? If it is a delta, candidates stuck across multiple weeks would disappear.
- **Customer answer:** A full snapshot of all open applications each week; process each file independently.

### 2. What does one row represent, and how should conflicting duplicates be resolved?

- **Question:** Is each row the current state of one application or a status-history event? Which row is current when the same person and job appear with different statuses? (Sample: `Rosa Lopez` / `Plumber` and `Tara Reyes` / `HVAC Technician`.)
- **Customer answer:** One row is the current application snapshot. Drop exact duplicates and report them. Flag conflicting rows for the Office Manager instead of silently choosing one.

### 3. How should one person applying to multiple jobs be handled?

- **Question:** Should each job application be evaluated and listed separately, or should the candidate be collapsed into one entry? What identifies a candidate and an application?
- **Customer answer:** Email is the Candidate key; email + Job Title is the Application key. Evaluate and show each Application separately; progress on one does not clear another.

### 4. What is the complete status list, and which statuses mean "stuck"?

- **Question:** Which statuses exist, which are closed, and which trigger stuckness? Should `New candidate`, `Send Assessment`, `Interview Scheduled`, and `Offer Sent` count as stale after a week?
- **Customer answer:** Use the Stuck policy table above, including unknown statuses being routed to the Office Manager. Status-to-action mapping remains configurable.

### 5. What grace period and day-counting rule apply?

- **Question:** Are `Assessment Completed` and `Interview Requested` stuck immediately or after a grace period? Does "more than a week" mean more than 7 calendar days or 7+ business days?
- **Customer answer:** Immediate for both; calendar days from Status Date to the As-of Date; trigger strictly above 7 days; As-of Date is configurable.

### 6. Who owns candidates with no Hiring Manager?

- **Question:** All blank-manager rows in the sample are `Electrician`. Is there a manager mapping? If not, who receives these?
- **Customer answer:** Never infer a manager from Job Title without an explicit mapping. Unresolved rows go to the Office Manager's Exception list and are never dropped.

### 7. What should happen when Status Date is missing?

- **Question:** Should immediate-stuck candidates with no date still appear? What about statuses that depend on age?
- **Customer answer:** Immediate-stuck Applications appear with days marked unknown; age-dependent rows go to the Office Manager's Exception list. Never substitute a date.

### 8. Is Status always authoritative over Assessment Score?

- **Question:** Can a filled score mean the assessment is complete while Status lags, or is Status always trusted?
- **Customer answer:** Status is the sole source of truth. Report status/score mismatches as data notes; never infer a different stage from score.

### 9. Are slash dates always US `MM/DD/YYYY`?

- **Question:** The sample implies month-first because `11/30/2026` exists, but `12/11/2026` would be ambiguous. Will future exports stay in US format?
- **Customer answer:** Parse ISO, `D Mon YYYY`, and US `M/D/YYYY`; flag ambiguous or invalid dates. Prefer standardizing exports on ISO dates.

## Open design questions

None. The definition-level frontier is empty. Remaining choices are implementation details for the spec (for example, manager filename slug rules, how generated files are recognized for safe regeneration, module layout, and test fixtures).
