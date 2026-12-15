# Weekly Stuck List Tool

**Requirement: Python 3.9 or newer.** No third-party packages are needed, so there is nothing to install with `pip`. The tool uses only the Python standard library, works offline, and keeps candidate data on your computer.

The primary interface is a local web app: one command starts a localhost-only server and opens your browser, where the Office Manager uploads one weekly Discovered Export CSV and generates the Office Manager Index and one self-contained HTML Stuck List per Hiring Manager who has at least one Stuck Application. The CLI remains a supported internal/fallback entry point with the same policy, config, output, and safety rules. Both interfaces never edit the Export, silently drop rows, or guess missing data: Exact Duplicates, Conflicts, Exceptions, Data Notes, ignored columns, and foreign files are all reported.

## Web quickstart

Run this one command from the repository root. The sample Export and shipped `config.json` are included, so setup is just opening a terminal with Python 3.9+ available.

```bash
python -m stuck_report.web
```

On Windows, you can also double-click `start_app.bat` in the repository folder. It changes to the repository folder, finds `py -3` or `python`, and runs the same `stuck_report.web` command. You can also run it from a terminal with optional web flags, for example `start_app.bat --no-browser --port 0`. If `python` is not on your `PATH`, use `py -m stuck_report.web` instead. On macOS or Linux, use `python3` if that is how Python 3 is installed.

The command starts a local server bound only to `127.0.0.1`, prints `Stuck Report web app running at http://127.0.0.1:8000/`, and opens that address in your default browser. Keep the terminal open while you use the app; press `Ctrl+C` in the terminal to stop the server when finished. For a headless or automated launch on a free loopback port without opening a browser, run `python -m stuck_report.web --no-browser --port 0`.

Try the sample Export in the browser:

1. Check the **Effective As-of Date** shown in the page header. With the shipped `config.json` (`"as_of_date": null`) it is the local run date.
2. In **Upload the Export**, choose `docs/practical-exercise-sample-export.csv` as the single CSV Export.
3. In **Check the As-of Date**, optionally enter `2026-11-30` in the As-of Date override field to reproduce the sample week. Leave it blank to use the effective date already shown.
4. Click **Generate**. The results view shows `Stuck Lists Generated`, `As-of Date: 2026-11-30`, a Run Summary, an **Open Office Manager Index** link to `/output/2026-11-30/index.html`, and links to the generated Hiring Manager Stuck Lists: Dana Wu (`dana-wu.html`) and Mike Torres (`mike-torres.html`). The sample summary shows 47 rows read, 20 Stuck Applications, and 2 Hiring Manager pages generated.
5. Click **Open Office Manager Index** or any Hiring Manager link to open the actual generated HTML file through the local server. The files are also written under `output/2026-11-30/` in the repository folder.

The effective As-of Date precedence in the web app is: the As-of Date override field (when non-blank), then a non-null `as_of_date` in the configured JSON config, then the machine's local run date. An invalid override shows a plain-English validation page and writes nothing.

## Weekly workflow for the Office Manager

1. Export the week's Applications from Discovered as a UTF-8 CSV.
2. Start the local web app with `python -m stuck_report.web` (or use the CLI fallback below).
3. On the upload page, choose the one CSV Export, confirm or override the As-of Date, and click **Generate**.
4. Review the results view's Run Summary and links. Click **Open Office Manager Index**.
5. On the Office Manager Index, review the Run Summary, Hiring Managers under "No stuck candidates this week", Exceptions, Conflicts, and Data Notes. Investigate or fix anything flagged; nothing is sent automatically and the input CSV is never changed.
6. Open each Hiring Manager's Stuck List page from the Index (or the results view). Click **Copy Stuck List** to copy the formatted table, then paste it into a Gmail or Outlook message. You can also select the table manually and copy it. The inline table styles keep borders, columns, and blank Assessment Score cells readable when pasted. The tool does not send email or create draft messages; one copy-paste per Hiring Manager is still required.

## CLI fallback

The CLI is a supported internal and fallback entry point. It uses the same shared generation path, JSON config, policy, HTML output, and safe regeneration rules as the web app. From the repository root:

```bash
python -m stuck_report docs/practical-exercise-sample-export.csv --as-of 2026-11-30
```

The command prints a short summary and finishes with exit status 0:

```text
Processed 47 rows: 20 Stuck Applications across 2 Hiring Managers.
Wrote 2 Hiring Manager page(s) and index: output/2026-11-30/index.html
```

The printed path uses your operating system's separator, so on Windows it appears as `output\2026-11-30\index.html`; it is the same file. Open `output/2026-11-30/index.html` to review the Office Manager Index and the linked Stuck Lists (`dana-wu.html` and `mike-torres.html`). The `--as-of 2026-11-30` flag makes this sample run reproducible. For a real weekly Export, omit it to use the As-of Date in `config.json` (or the local run date when `config.json` has `"as_of_date": null`), or pass the week's As-of Date. Replace the sample path with your Export path when running for real.

### CLI options

```text
python -m stuck_report EXPORT [--config PATH] [--out DIR] [--as-of YYYY-MM-DD]
```

| Argument / flag | Default | Valid values and meaning |
|---|---|---|
| `EXPORT` | Required | Path to the weekly Export CSV. |
| `--config PATH` | `config.json` in the current working directory | Path to the JSON policy config. |
| `--out DIR` | `output` in the current working directory | Base output directory. Output goes into a `YYYY-MM-DD` subfolder named for the effective As-of Date. |
| `--as-of YYYY-MM-DD` | Not set; falls back to config `as_of_date`, then the local run date | ISO date used for elapsed days and the output folder name. Overrides config. |

Successful CLI runs exit 0 and print the counts plus the Index path. Handled failures exit non-zero, print an `Error:` message to stderr with no traceback, and do not write or delete any output files. Command-line usage mistakes (for example a missing `EXPORT` path or unknown flag) print argparse's `usage:` message and also exit non-zero without changing files.

## Web app options and routes

The web app is launched with `python -m stuck_report.web`; it accepts only these optional flags and never accepts a network-wide bind address.

| Flag | Default | Valid values and meaning |
|---|---|---|
| `--config PATH` | `config.json` in the current working directory | Path to the JSON policy config used for browser runs. There is no browser-side policy editor. |
| `--out DIR` | `output` in the current working directory | Base output directory; generated pages go into its `YYYY-MM-DD` date subfolder. |
| `--port PORT` | `8000` | Loopback port from `0` to `65535`. `0` picks a free ephemeral port on `127.0.0.1`. Invalid ports and already-bound ports exit cleanly with a plain-English `Error:` message. |
| `--no-browser` | Browser opens automatically | Flag that suppresses automatic browser opening for automated or headless launches. |

| Route | Behavior |
|---|---|
| `GET /` | Simple HTML upload form: one CSV file input, the effective As-of Date, an optional As-of Date override field, and a Generate button. If the config cannot be read or validated, the page shows the plain-English error and generates nothing. |
| `POST /generate` | Accepts one multipart CSV upload plus an optional As-of Date override, runs the shared generation path, and returns HTTP 200 with the results view on success. Blocking validation failures return HTTP 400 with a plain-English error view, no traceback, and no created, changed, or deleted output files. |
| `GET /output/<YYYY-MM-DD>/<filename>.html` | Serves only tool-created generated HTML carrying the generator marker inside the configured date folder. Missing, foreign, invalid, directory, traversal, and out-of-tree paths return 404; arbitrary local files are never exposed. |

## Local-only privacy model

The web app is designed so candidate data stays on the Office Manager's machine:

- The server binds only to loopback `127.0.0.1`. There is no hosting, network-wide bind flag, or remote access.
- There is no authentication, database, upload persistence, temporary upload storage, or external network request. The uploaded CSV is processed in memory for that request; the only files written are the generated Index and Stuck List HTML files under the configured output date folder.
- Request bodies and uploaded CSV content are not logged, and candidate data is not placed in URLs. Results links contain only the As-of Date and generated manager slug filenames.
- The web UI and generated Index pages are self-contained HTML5 with inline CSS, no JavaScript, and no external stylesheets, fonts, images, scripts, or links. Each Stuck List page adds one small inline script for its Copy Stuck List button and has no external assets or links. The pages display a `Local only` privacy cue.
- The output route serves only marked generated HTML strictly inside the configured date folder and returns 404 for anything else.

## Export format

The Export must be UTF-8 CSV (an optional UTF-8 BOM is accepted). Columns are matched by header name, not by position. Required headers are:

- `Candidate Name`
- `Email`
- `Job Title`
- `Hiring Manager`
- `Status`
- `Status Date`
- `Assessment Score`

Header matching ignores case and outer whitespace/BOM, and columns can appear in any order. Fuzzy synonyms are not accepted. A missing or duplicated required header stops the run with a plain-English error and no output files. Extra headers are accepted, ignored for policy and pages, and named under `Ignored extra columns` in the Run Summary.

Field values are not fuzzy-matched or silently corrected:

- A **Candidate** is identified by normalized Email. An **Application** is identified by normalized Email + Job Title. For identity matching, Email and Job Title are trimmed of outer whitespace and compared case-insensitively; original values are displayed.
- `Status` is trimmed of outer whitespace and matched to `config.json` case-sensitively.
- `Status Date` is parsed only in these forms: ISO `YYYY-MM-DD`, `D Mon YYYY`/`DD Mon YYYY` with English three-letter month abbreviations (for example `29 Nov 2026`), and US `M/D/YYYY`/`MM/DD/YYYY`. Slash dates are month-first; day-first strings, invalid calendar dates, future dates after the As-of Date, and unsupported formats become Exceptions and are never guessed.
- A blank `Status Date` is treated as missing, not as "today" or zero days.
- CSV line numbers in reports start at the header as line 1, so the first data row is line 2.
- The web app accepts header-only Exports as a successful zero-row run (an Index link and no Hiring Manager links) and reports malformed CSV rows as Exceptions rather than crashing.

## Stuck policy

The shipped `config.json` encodes this policy and is shared by the web app and CLI:

| Status | Stuck trigger | Suggested Next Action |
|---|---|---|
| `New candidate` | More than 7 days in status | Contact candidate and send assessment, or close if no longer active |
| `Send Assessment` | More than 7 days in status | Remind candidate to complete assessment; close if unresponsive |
| `Assessment Completed` | Immediately | Call candidate to schedule interview |
| `Interview Requested` | Immediately | Follow up on the interview invitation and help them book |
| `Interview Scheduled` | More than 7 days in status | Confirm the interview took place and update the status |
| `Offer Sent` | More than 7 days in status | Follow up on the offer and update the status |
| `Rejected` | Never | — |

- **Immediate** means the Application is stuck as soon as that Status is current, regardless of elapsed days.
- **Stale** means the Application becomes stuck only when elapsed calendar days from Status Date to the As-of Date is **strictly greater** than `stale_days`. With the default of 7, exactly 7 elapsed days is not stuck; 8 or more is stuck.
- If an immediate-stuck Application is also older than the stale threshold, its Stuck Reason includes both the immediate follow-up reason and the stale-duration reason.
- Days Stuck is the whole number of calendar days from Status Date to the As-of Date. Immediate-stuck Applications with a missing or unusable Status Date still appear on the Hiring Manager's Stuck List with `unknown` days and are also reported in Exceptions. Stale-only Applications with a missing or unusable Status Date cannot be evaluated and appear only in Exceptions.
- Unknown Statuses are never guessed into a stuck category; they go to Exceptions.
- A blank Hiring Manager is never inferred from Job Title; the Application goes to Exceptions.
- Assessment Score never determines Status or stuck eligibility. It is shown on each Hiring Manager's Stuck List (blank when missing).
- Hiring Manager rows are sorted by known days stuck descending, then rows with unknown days last, then Candidate name and Job Title alphabetically (case-insensitive).

### Why `Interview Scheduled` is stale-stuck after 7 days

The Export has no interview-date column. The tool cannot tell whether an `Interview Scheduled` Application has a future interview or is an overdue scheduling record, so under the current policy it follows up once the Status has been unchanged for more than 7 days. Changing that behavior is a config change, not a code change.

## Configuration

Both the web app and CLI read `config.json` from the current working directory by default; use `--config PATH` to read another file. The web app uses this JSON policy config for every browser run and has no browser-side policy editor. JSON itself has no comments, so this section documents every key. Invalid JSON, missing required keys, unknown keys, wrong types, negative thresholds, invalid dates, unsupported `stuck` values, or missing actions for stuck Statuses stop the run with a clear error naming the offending key/value and leave existing outputs untouched; in the web app the error is shown in plain English on the page and in the validation view.

| Key | Required? | Valid values | Shipped default | Meaning |
|---|---|---|---|---|
| `stale_days` | Yes | Non-negative integer (`0`, `1`, `2`, ...) | `7` | Number of elapsed calendar days after which a `stale` Status becomes stuck. The trigger is strictly greater than this number. |
| `as_of_date` | No | `null`, omitted, or ISO date string `YYYY-MM-DD` | `null` | Reference date for elapsed-day calculations. Web precedence: override field, then non-null config date, then local run date. CLI precedence: `--as-of`, then non-null config date, then local run date. The output folder is named with the effective As-of Date. |
| `statuses` | Yes | JSON object mapping exact Status names to rule objects | Policy table above | Statuses not listed here are reported as Unknown Status Exceptions. |
| `statuses.<name>.stuck` | Yes | `"immediate"`, `"stale"`, or `"never"` | Per policy table | How that Status triggers stuckness. |
| `statuses.<name>.action` | Yes for `immediate` and `stale`; must be absent, `null`, or empty for `never` | Non-empty string for stuck Statuses; `null`/empty/absent for `never` | Per policy table | Suggested Next Action shown to the Hiring Manager. |

Unknown top-level keys and unknown keys inside a status rule are rejected, so typos do not quietly change policy. The full shipped `config.json` is an editable example:

```json
{
  "stale_days": 7,
  "as_of_date": null,
  "statuses": {
    "New candidate": {
      "stuck": "stale",
      "action": "Contact candidate and send assessment, or close if no longer active"
    },
    "Send Assessment": {
      "stuck": "stale",
      "action": "Remind candidate to complete assessment; close if unresponsive"
    },
    "Assessment Completed": {
      "stuck": "immediate",
      "action": "Call candidate to schedule interview"
    },
    "Interview Requested": {
      "stuck": "immediate",
      "action": "Follow up on the interview invitation and help them book"
    },
    "Interview Scheduled": {
      "stuck": "stale",
      "action": "Confirm the interview took place and update the status"
    },
    "Offer Sent": {
      "stuck": "stale",
      "action": "Follow up on the offer and update the status"
    },
    "Rejected": {
      "stuck": "never",
      "action": null
    }
  }
}
```

Common edits:

- **Change the stale threshold:** set `"stale_days": 10` to make stale Statuses wait until 11+ elapsed days.
- **Pin the As-of Date:** set `"as_of_date": "2026-11-30"` for repeatable runs, or leave `null` to use the local run date. In the web app the As-of Date override field wins for that upload; in the CLI `--as-of YYYY-MM-DD` overrides it for that run.
- **Change a Status policy:** change its `stuck` value to `"immediate"`, `"stale"`, or `"never"`. Immediate and stale rules need a non-empty `action`; a never-stuck rule needs `"action": null` (or no action/blank action).
- **Change wording:** edit the `action` string for a Status. It appears in the Suggested Next Action column.
- **Add or handle a new Discovered Status:** add an entry under `statuses` with its rule and action. Until you do, rows with that Status are listed under Exceptions rather than guessed.

## Output folder and pages

For an As-of Date of `2026-11-30` with the sample Export, the default output for both the web app and CLI is:

```text
output/
└── 2026-11-30/
    ├── index.html          Office Manager Index: summary, links, Exceptions, Data Notes
    ├── dana-wu.html        Stuck List for Dana Wu
    └── mike-torres.html    Stuck List for Mike Torres
```

**Office Manager Index (`index.html`)** shows the As-of Date, links to every Hiring Manager's Stuck List using relative filenames, the Run Summary, Hiring Managers under "No stuck candidates this week", Exceptions grouped by category, and Data Notes. The Run Summary reports rows read, Exact Duplicates dropped, Conflicts, each Exception count, Stuck Applications, `Hiring Manager pages generated`, zero-stuck Hiring Managers, Data Notes, ignored extra column names, and foreign files in the date folder.

**Stuck List pages** are generated only for Hiring Managers with at least one Stuck Application. Each page shows the Hiring Manager name, As-of Date, and a table with these columns: Candidate, Email, Job Title, Status, Stuck Reason, Days Stuck, Suggested Next Action, Assessment Score. Missing Assessment Score is an empty cell; missing/unusable dates show `unknown` days.

Pages are self-contained HTML5 with UTF-8 encoding, inline CSS, simple semantic tables, and no external stylesheets, fonts, images, scripts, or links. The Index has no JavaScript. Each Stuck List page includes one inline script for the Copy Stuck List button, which copies the formatted table for Gmail or Outlook. Pages open offline in any browser and paste cleanly into Gmail or Outlook. Every value from the Export is HTML-escaped. Filenames are deterministic lowercase slugs of the Hiring Manager name (with `-2`, `-3`, and so on for collisions). The web results view links to the same files through `/output/<YYYY-MM-DD>/<filename>.html`; the Index and Stuck List pages keep their relative links unchanged from the CLI output.

### Rerunning and foreign files

Running for a different As-of Date creates a separate date folder and leaves earlier folders untouched. Rerunning the same As-of Date from the web app or CLI replaces the current tool-created pages and removes stale tool-created Stuck List pages, so old lists do not linger.

The tool recognizes its own pages by a fixed generator marker in the HTML metadata. Anything else in the date folder (your notes, other files, or HTML the tool did not create) is treated as a **foreign file**: it is never deleted or modified and is named under `Foreign files` in the Run Summary and Index. If a file the tool needs to write (for example `index.html` or a manager page) is already occupied by a foreign file, the run aborts with an error before deleting or writing anything; in the web app this appears as a validation error and existing files stay unchanged.

## How messy data is reported

Nothing is changed silently. Every adjustment or unresolved problem is reported on `index.html`, with CSV line numbers and identifying fields where available. A single CSV line can appear in more than one category. In the web app, upload the Export and open the Index from the results view to review them; the CLI writes the same Index to the output folder.

- **Exact Duplicate:** an Export CSV line identical to an earlier CSV line in every raw field, including extra columns. The first occurrence is kept; later copies are dropped and reported with both line numbers and identifying fields. Dropped duplicates do not appear on Hiring Manager lists.
- **Conflict:** multiple non-identical rows for the same Application (same normalized Email + Job Title) disagree on one or more fields. Every conflicting row and its values is shown; the whole Application is excluded from Hiring Manager lists and Data Notes until the Office Manager reviews it. The tool never picks a "latest" or "furthest-progressed" row.
- **Exceptions:** rows or Applications that cannot be classified confidently. They are grouped by category: Missing Hiring Manager, Missing Status Date, Invalid or Ambiguous Status Date, Unknown Status, and Malformed Row. A malformed row (wrong field count or broken CSV structure) is reported instead of crashing the run.
- **Data Notes:** non-blocking status/score observations that never change Status or stuck eligibility. The two cases are `Assessment Completed` with a blank Assessment Score, and any Assessment Score present while Status is `New candidate` or `Send Assessment`.
- **Ignored extra columns:** unexpected headers are accepted, excluded from policy and Stuck Lists, and listed by name in the Run Summary.
- **Foreign files:** files in the date folder not created by the tool are left untouched and named in the Run Summary and Index.

Invalid or future Status Dates, unknown Statuses, missing Hiring Managers, missing Status Dates, malformed rows, Conflicts, and Exact Duplicates are reported on the Index instead of stopping the run. A header-only Export succeeds with a zero-row Run Summary and no Stuck List pages; a file with no header row is a blocking validation error.

## Why HTML output, and what is deferred

V1 produces self-contained HTML because the Office Manager's job is to review data problems and paste each Hiring Manager's list into email. A self-contained HTML page opens offline in any browser, needs no installation, keeps a readable tabular structure when copied into Gmail or Outlook, and avoids mail-client-specific `.eml` behavior. The local web app makes the same pages reachable from the browser after upload while keeping the CLI fallback and generated file structure intact. The trade-off is that HTML is not itself an email: the Office Manager still copies each manager table into a message. Plain-text email drafts and `.eml` files are deferred to future work.

## Troubleshooting

For config, Export, As-of Date, and output-safety failures, the CLI prints `Error: ...` to stderr, exits non-zero, and leaves existing outputs untouched. The web app shows the plain-English error in the form/validation view, returns HTTP 400, includes no traceback, and also leaves existing outputs untouched. Command-line usage mistakes (for example a missing `EXPORT` path or unknown flag) print argparse's `usage:` message and exit non-zero without writing or deleting files.

| Message or symptom | Where | What it means / what to do |
|---|---|---|
| `this tool requires Python 3.9 or newer; you are running Python ...` | Web or CLI startup | Python is too old. Install Python 3.9+ and rerun with that interpreter. |
| `Error: port must be between 0 and 65535, got ...` | Web launch | `--port` is outside the valid range. Use `0` for a free loopback port or a valid port such as `8000`. |
| `Error: could not start web server on 127.0.0.1:...` | Web launch | The chosen port is already in use or cannot be bound. Stop the other process or use `--port 0`. |
| `unrecognized arguments: --host` or `usage: stuck_report.web ...` | Web launch | The web app always binds loopback `127.0.0.1` and does not accept a network host flag. Remove `--host`; use `python -m stuck_report.web --help`. |
| `Please choose a CSV Export file to upload.` | Web validation view | No file was selected. Choose one CSV Export and click Generate. |
| `Request must be a multipart/form-data upload with one CSV Export.` / `Upload request is malformed: ...` / `Upload request must include exactly one CSV Export file.` | Web validation view | The upload was malformed or contained the wrong number of files. Use the browser form and one CSV file. |
| `Uploaded CSV Export must be UTF-8 encoded text.` | Web validation view | The uploaded file is not UTF-8 text. Re-export the CSV as UTF-8. |
| `As-of Date override must be an ISO date (YYYY-MM-DD), got ...` | Web validation view | The optional override is invalid. Enter a real date such as `2026-11-30` or leave the field blank. |
| `--as-of must be an ISO date (YYYY-MM-DD), got ...` | CLI | The CLI date is invalid. Pass a real calendar date such as `2026-11-30`. |
| `could not read config file ...` | Web or CLI | The config path is missing or unreadable. Check the path, or pass `--config PATH`. Default is `config.json` in the current working directory. |
| `config file ... is not valid JSON at line ... column ...` | Web or CLI | JSON syntax error. Fix the quoted line/column, for example a missing comma or trailing brace. |
| `unknown config key(s): ...` or `config is missing required key: ...` | Web or CLI | A typo or missing required key. Use only `stale_days`, `as_of_date`, and `statuses`, and include required keys. |
| `config must be a JSON object` / `config key statuses must be an object` / `status rule for '...' must be an object` | Web or CLI | A config value has the wrong JSON shape. Use an object at the root, an object for `statuses`, and one object per status rule. |
| `config key stale_days must be a non-negative integer` | Web or CLI | Threshold is a string, boolean, negative, or not an integer. Use a whole number such as `7` or `10`. |
| `config key as_of_date must be a string, got ...` | Web or CLI | Config date is not a string or `null`. Quote an ISO date such as `"2026-11-30"`, or use `null` to use the run date. |
| `config key as_of_date must be an ISO date (YYYY-MM-DD), got ...` | Web or CLI | Config date string is invalid. Use a real ISO date such as `"2026-11-30"`, or `null` to use the run date. |
| `status rule for '...' has unsupported stuck value ...` / `status rule for '...' has invalid stuck value ...` | Web or CLI | The `stuck` value is not supported or not a string. Use `"immediate"`, `"stale"`, or `"never"`. |
| `status '...' is immediate and requires a non-empty action` / `status '...' is stale and requires a non-empty action` | Web or CLI | A stuck Status is missing its action text. Add a non-empty `action` string. |
| `status '...' is never stuck and must have no action, got ...` | Web or CLI | A never-stuck Status has an action. Set its `action` to `null`, blank, or omit it. |
| `action for status '...' must be a string, got ...` | Web or CLI | Action is neither text nor `null`. Use a text action for a stuck Status, or `null` for a never-stuck Status. |
| `could not read Export file ...` | CLI | Export path is wrong or unreadable. Check the path and file permissions. |
| `Export is empty: no CSV header row was found` / `Export has no CSV header row` | Web or CLI | The file is empty, whitespace-only, or has no header. Export the CSV again; a valid header-only file is allowed for a zero-row week. |
| `Export header is not valid CSV: ...` | Web or CLI | The header row has malformed CSV quoting or structure. Fix the header or export the CSV again. |
| `Export is missing required header(s): ...` / `Export has duplicate required header(s): ...` | Web or CLI | Required columns are absent or duplicated. Fix the header names so each required header appears once. |
| `Output file ... already exists and was not created by stuck_report; refusing to overwrite it` | Web validation view or CLI | A planned output filename is occupied by a foreign file. Move or rename your file, or choose a different `--out` folder. |
| `An unexpected error occurred while generating the Stuck Lists.` | Web 500 page | An unexpected server error occurred; no traceback is shown. Restart the web app and retry, keeping your existing output files untouched. |

## Submission package

The final submission index is [`SUBMISSION.md`](SUBMISSION.md). It links the write-up, the definition of done and customer questions, captured evidence, raw agent session logs, and the setup and contact answers section. The write-up is in [`docs/submission-writeup.md`](docs/submission-writeup.md), and the captured evidence is in [`docs/submission-evidence.md`](docs/submission-evidence.md).

## Running the tests

Tests use only Python's standard-library `unittest`; no test packages need installing. From the repository root:

```bash
python -m unittest discover -s tests -v
```

Useful focused commands:

```bash
python -m unittest tests.test_web -v
python -m unittest tests.test_readme -v
python -m unittest tests.test_cli -v
python -m unittest tests.test_ui_ux_redesign -v
python -m unittest tests.test_config_contract -v
python -m unittest tests.test_large_export -v
```

`tests.test_web` starts the real local server on a loopback ephemeral port with temporary config/output paths and exercises the HTTP/web boundary, including validation errors, generated page links, privacy/static containment, and a 10,000+ row upload. The large-Export CLI test generates 50,000 rows in a temporary directory, runs the real CLI, verifies expected summary counts and pages, and prints elapsed time without a brittle tight timing limit. Captured evidence is in [`docs/large-export-evidence.md`](docs/large-export-evidence.md), [`docs/messy-export-evidence.md`](docs/messy-export-evidence.md), and [`docs/ui-ux-redesign-evidence.md`](docs/ui-ux-redesign-evidence.md). Architecture notes are in [`docs/architecture.md`](docs/architecture.md), domain definitions are in [`GLOSSARY.md`](GLOSSARY.md), and the customer decisions behind the policy are in [`docs/definition-of-done.md`](docs/definition-of-done.md).
