# Weekly Stuck List Tool

**Requirement: Python 3.9 or newer.** No third-party packages are needed, so there is nothing to install with `pip`. The tool uses only the Python standard library and works offline.

This command-line tool turns one weekly Discovered Export CSV into an Office Manager Index and one self-contained HTML Stuck List per Hiring Manager who has at least one Stuck Application. It never edits the Export, silently drops rows, or guesses missing data: Exact Duplicates, Conflicts, Exceptions, Data Notes, ignored columns, and foreign files are all reported.

## Quickstart

Run these commands from the repository root. The sample Export and shipped `config.json` are included, so setup is just opening a terminal with Python 3.9+ available.

```bash
python -m stuck_report docs/practical-exercise-sample-export.csv --as-of 2026-11-30
```

On Windows, if `python` is not on your `PATH`, use `py -m stuck_report ...` instead. On macOS or Linux, use `python3` if that is how Python 3 is installed.

The command prints a short summary and finishes with exit status 0:

```text
Processed 47 rows: 20 Stuck Applications across 2 Hiring Managers.
Wrote 2 Hiring Manager page(s) and index: output/2026-11-30/index.html
```

The printed path uses your operating system's separator, so on Windows it appears as `output\2026-11-30\index.html`; it is the same file. Open `output/2026-11-30/index.html` in a browser. The folder also contains one Stuck List page per Hiring Manager with Stuck Applications for the sample: `dana-wu.html` and `mike-torres.html`. The `--as-of 2026-11-30` flag makes this sample run reproducible; for a real weekly Export, omit it to use the As-of Date in `config.json` (or the local run date when `config.json` has `"as_of_date": null`), or pass the week's As-of Date.

For a real weekly run, replace the sample path with your Export path:

```bash
python -m stuck_report path/to/weekly-export.csv
```

## Weekly workflow for the Office Manager

1. Export the week's Applications from Discovered as a UTF-8 CSV.
2. Run `python -m stuck_report path/to/export.csv` (add `--as-of YYYY-MM-DD` to pin the week's reference date).
3. Open `output/<as-of-date>/index.html` in a browser.
4. Review the Run Summary, Exceptions, Conflicts, and Data Notes on the Index. Fix or investigate anything flagged; nothing is sent automatically.
5. Open each Hiring Manager's Stuck List page from the links on the Index. Select the Stuck List table (or the whole page) in the browser, copy it, and paste it into a Gmail or Outlook message. The inline table styles preserve columns and readable formatting when pasted. The tool does not send email or create draft messages; one copy-paste per Hiring Manager is still required.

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

## Stuck policy

The shipped `config.json` encodes this policy:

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
- Days Stuck is the whole number of calendar days from Status Date to the As-of Date. Immediate-stuck Applications with a missing or unusable Status Date still appear on the Hiring Manager list with `unknown` days and are also reported in Exceptions. Stale-only Applications with a missing or unusable Status Date cannot be evaluated and appear only in Exceptions.
- Unknown Statuses are never guessed into a stuck category; they go to the Exceptions list.
- A blank Hiring Manager is never inferred from Job Title; the Application goes to Exceptions.
- Assessment Score never determines Status or stuck eligibility. It is shown on each Hiring Manager's Stuck List (blank when missing).
- Hiring Manager rows are sorted by known days stuck descending, then rows with unknown days last, then Candidate name and Job Title alphabetically (case-insensitive).

### Why `Interview Scheduled` is stale-stuck after 7 days

The Export has no interview-date column. The tool cannot tell whether an `Interview Scheduled` Application has a future interview or is an overdue scheduling record, so under the current policy it follows up once the Status has been unchanged for more than 7 days. Changing that behavior is a config change, not a code change.

## Configuration

By default the tool reads `config.json` from the current working directory; use `--config PATH` to read another file. JSON itself has no comments, so this section documents every key. Invalid JSON, missing required keys, unknown keys, wrong types, negative thresholds, invalid dates, unsupported `stuck` values, or missing actions for stuck Statuses stop the run with a clear error naming the offending key/value and leave existing outputs untouched.

| Key | Required? | Valid values | Shipped default | Meaning |
|---|---|---|---|---|
| `stale_days` | Yes | Non-negative integer (`0`, `1`, `2`, ...) | `7` | Number of elapsed calendar days after which a `stale` Status becomes stuck. The trigger is strictly greater than this number. |
| `as_of_date` | No | `null`, omitted, or ISO date string `YYYY-MM-DD` | `null` | Reference date for elapsed-day calculations. Precedence: `--as-of` CLI flag, then a non-null `as_of_date`, then the machine's local run date. The output folder is named with the effective As-of Date. |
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
- **Pin the As-of Date:** set `"as_of_date": "2026-11-30"` for repeatable runs, or leave `null` to use the run date. `--as-of YYYY-MM-DD` overrides it for one run.
- **Change a Status policy:** change its `stuck` value to `"immediate"`, `"stale"`, or `"never"`. Immediate and stale rules need a non-empty `action`; a never-stuck rule needs `"action": null` (or no action/blank action).
- **Change wording:** edit the `action` string for a Status. It appears in the Suggested Next Action column.
- **Add or handle a new Discovered Status:** add an entry under `statuses` with its rule and action. Until you do, rows with that Status are listed under Exceptions rather than guessed.

## Command-line options

```text
python -m stuck_report EXPORT [--config PATH] [--out DIR] [--as-of YYYY-MM-DD]
```

| Argument / flag | Default | Valid values and meaning |
|---|---|---|
| `EXPORT` | Required | Path to the weekly Export CSV. |
| `--config PATH` | `config.json` in the current working directory | Path to the JSON policy config. |
| `--out DIR` | `output` in the current working directory | Base output directory. Output goes into a `YYYY-MM-DD` subfolder named for the effective As-of Date. |
| `--as-of YYYY-MM-DD` | Not set; falls back to config `as_of_date`, then the local run date | ISO date used for elapsed days and the output folder name. Overrides config. |

Successful runs exit 0 and print the counts plus the Index path. Handled failures exit non-zero, print an `Error:` message to stderr with no traceback, and do not write or delete any output files.

## Output folder and pages

For an As-of Date of `2026-11-30` with the sample Export, the default output is:

```text
output/
└── 2026-11-30/
    ├── index.html          Office Manager Index: summary, links, Exceptions, Data Notes
    ├── dana-wu.html        Stuck List for Dana Wu
    └── mike-torres.html    Stuck List for Mike Torres
```

**Office Manager Index (`index.html`)** shows the As-of Date, links to every Hiring Manager's Stuck List, the Run Summary, Hiring Managers under "No stuck candidates this week", every Exception category, and Data Notes. The Run Summary reports rows read, Exact Duplicates dropped, Conflicts, each Exception count, Stuck Applications, `Hiring Manager pages generated`, zero-stuck Hiring Managers, Data Notes, ignored extra column names, and foreign files in the date folder.

**Stuck List pages** are generated only for Hiring Managers with at least one Stuck Application. Each page shows the Hiring Manager name, As-of Date, and a table with these columns: Candidate, Email, Job Title, Status, Stuck Reason, Days Stuck, Suggested Next Action, Assessment Score. Missing Assessment Score is an empty cell; missing/unusable dates show `unknown` days.

Pages are self-contained HTML5 with UTF-8 encoding, inline CSS, simple semantic tables, no JavaScript, and no external stylesheets, fonts, images, scripts, or links. They open offline in any browser and paste cleanly into Gmail or Outlook. Every value from the Export is HTML-escaped. Filenames are deterministic lowercase slugs of the Hiring Manager name (with `-2`, `-3`, and so on for collisions).

### Rerunning and foreign files

Running for a different As-of Date creates a separate date folder and leaves earlier folders untouched. Rerunning the same As-of Date replaces the current tool-created pages and removes stale tool-created Stuck List pages, so old lists do not linger.

The tool recognizes its own pages by a fixed generator marker in the HTML metadata. Anything else in the date folder (your notes, other files, or HTML the tool did not create) is treated as a **foreign file**: it is never deleted or modified and is named under `Foreign files` in the Run Summary and Index. If a file the tool needs to write (for example `index.html` or a manager page) is already occupied by a foreign file, the run aborts with an error before deleting or writing anything.

## How messy data is reported

Nothing is changed silently. Every adjustment or unresolved problem is reported on `index.html`, with CSV line numbers and identifying fields where available. A row can appear in more than one category.

- **Exact Duplicate:** an Export row identical to an earlier row in every raw field, including extra columns. The first row is kept; later copies are dropped and reported with both line numbers and identifying fields. Dropped duplicates do not appear on Hiring Manager lists.
- **Conflict:** multiple non-identical rows for the same Application (same normalized Email + Job Title) disagree on one or more fields. Every conflicting row and its values is shown; the whole Application is excluded from Hiring Manager lists and Data Notes until the Office Manager reviews it. The tool never picks a "latest" or "furthest-progressed" row.
- **Exceptions:** rows or Applications that cannot be classified confidently. They are grouped by category: Missing Hiring Manager, Missing Status Date, Invalid or Ambiguous Status Date, Unknown Status, and Malformed Row. A malformed row (wrong field count or broken CSV structure) is reported instead of crashing the run.
- **Data Notes:** non-blocking status/score observations that never change Status or stuck eligibility. The two cases are `Assessment Completed` with a blank Assessment Score, and any Assessment Score present while Status is `New candidate` or `Send Assessment`.
- **Ignored extra columns:** unexpected headers are accepted, excluded from policy and Stuck Lists, and listed by name in the Run Summary.
- **Foreign files:** files in the date folder not created by the tool are left untouched and named in the Run Summary and Index.

## Why HTML output, and what is deferred

V1 produces self-contained HTML because the Office Manager's job is to review data problems and paste each Hiring Manager's list into email. A self-contained HTML page opens offline in any browser, needs no installation, keeps a readable tabular structure when copied into Gmail or Outlook, and avoids mail-client-specific `.eml` behavior. The trade-off is that HTML is not itself an email: the Office Manager still copies each manager table into a message. Plain-text email drafts and `.eml` files are deferred to future work.

## Troubleshooting

Config, Export, As-of Date, and output-safety failures print `Error: ...` to stderr, exit non-zero, and leave existing outputs untouched. Command-line usage mistakes (for example a missing `EXPORT` path or an unknown flag) print argparse's `usage:` message and also exit non-zero without writing or deleting files.

| Message or symptom | What it means | What to do |
|---|---|---|
| `this tool requires Python 3.9 or newer; you are running Python ...` | Python is too old. | Install Python 3.9+ and rerun with that interpreter. |
| `could not read config file ...` | The config path is missing or unreadable. | Check the path, or pass `--config PATH`. Default is `config.json` in the current working directory. |
| `config file ... is not valid JSON at line ... column ...` | JSON syntax error. | Fix the quoted line/column, for example a missing comma or trailing brace. |
| `unknown config key(s): ...` or `config is missing required key: ...` | A typo or missing required key. | Use only `stale_days`, `as_of_date`, and `statuses`, and include required keys. |
| `config must be a JSON object` / `config key statuses must be an object` / `status rule for '...' must be an object` | A config value has the wrong JSON shape. | Use an object at the root, an object for `statuses`, and one object per status rule. |
| `config key stale_days must be a non-negative integer` | Threshold is a string, boolean, negative, or not an integer. | Use a whole number such as `7` or `10`. |
| `config key as_of_date must be an ISO date (YYYY-MM-DD), got ...` | Config date is invalid or not a string. | Use a real ISO date string such as `"2026-11-30"`, or `null` to use the run date. |
| `status rule for '...' has unsupported stuck value ...` / `requires a non-empty action` / `is never stuck and must have no action` | A status rule is incomplete or contradictory. | Use `immediate`, `stale`, or `never`; give immediate/stale rules a non-empty action and never rules no action. |
| `action for status '...' must be a string, got ...` | Action is neither text nor `null`. | Use a text action for a stuck Status, or `null` for a never-stuck Status. |
| `--as-of must be an ISO date (YYYY-MM-DD), got ...` | CLI date is invalid. | Pass a real calendar date such as `2026-11-30`. |
| `could not read Export file ...` | Export path is wrong or unreadable. | Check the path and file permissions. |
| `Export is empty: no CSV header row was found` / `Export has no CSV header row` | The file is empty, whitespace-only, or has no header. | Export the CSV again; a valid header-only file is allowed for a zero-row week. |
| `Export header is not valid CSV: ...` | The header row has malformed CSV quoting or structure. | Fix the header or export the CSV again. |
| `Export is missing required header(s): ...` / `Export has duplicate required header(s): ...` | Required columns are absent or duplicated. | Fix the header names so each required header appears once. |
| `usage: stuck_report ...` / `unrecognized arguments: ...` | The command is missing `EXPORT` or uses an unknown flag. | Include the Export path and only the flags in the Command-line options table; use `python -m stuck_report --help`. |
| `Output file ... already exists and was not created by stuck_report; refusing to overwrite it` | A planned output filename is occupied by a foreign file. | Move or rename your file, or choose a different `--out` folder. |

Invalid or future Status Dates, unknown Statuses, missing Hiring Managers, missing Status Dates, malformed rows, Conflicts, and Exact Duplicates are reported on the Index instead of stopping the run.

## Running the tests

Tests use only Python's standard-library `unittest`; no test packages need installing. From the repository root:

```bash
python -m unittest discover -s tests -v
```

Useful focused commands:

```bash
python -m unittest tests.test_cli -v
python -m unittest tests.test_config_contract -v
python -m unittest tests.test_readme -v
python -m unittest tests.test_large_export -v
```

The large-Export test generates 50,000 rows in a temporary directory, runs the real CLI, verifies the expected summary counts and pages, and prints elapsed time without a brittle tight timing limit. Captured evidence is in [`docs/large-export-evidence.md`](docs/large-export-evidence.md). Domain definitions are in [`GLOSSARY.md`](GLOSSARY.md), and the customer decisions behind the policy are in [`docs/definition-of-done.md`](docs/definition-of-done.md).
