# Architecture Notes

Running architecture notes for the local stuck-candidates tool. The customer-facing decisions and vocabulary live in `docs/definition-of-done.md` and `GLOSSARY.md`.

## Existing core

The packaged tool is a Python 3.9+ standard-library application. Its core is split across configuration loading and validation, CSV ingestion, date parsing, policy evaluation, HTML rendering, the CLI, and the Python version guard. The CLI currently orchestrates those pieces directly: load config, resolve the As-of Date, read the Export, parse, evaluate, render, check output safety, write HTML, and print the summary.

Generated Office Manager Index and Hiring Manager pages stay self-contained HTML with inline CSS and no external assets. The Index and web UI pages have no JavaScript. Each Hiring Manager page includes one inline script for the Copy Stuck List button. Output regeneration recognizes tool-created pages by the existing generator marker, leaves foreign files untouched, reports them, and aborts on target-filename collisions.

## Shared report-generation path

The local web app must not duplicate CLI orchestration or change core rules. Extract a shared report-generation service used by both the CLI and the web server:

- Accept an Export provided as text plus the config location/policy, optional As-of Date override, and output base directory.
- Run the existing parse, evaluate, render, foreign-file check, collision preflight, and safe write/regeneration flow.
- Return a structured result for the caller: effective As-of Date, output date folder, Index path, generated manager pages and filenames, Run Summary/outcome counts, and foreign-file information.
- Raise the existing domain errors for validation failures. Callers format errors appropriately: the CLI keeps its current stderr/exit behavior; the web app renders the plain-English error in its validation view.
- Preserve the CLI as a supported fallback with unchanged arguments, stdout, stderr, exit codes, and generated files.

## Local web app

Proposed interface and runtime shape:

- Primary command: `python -m stuck_report.web` (one command). Optional launch flags support non-default config/output paths, an explicit port, and browser suppression for automated tests; default behavior binds a loopback address, starts the server, and opens the browser.
- Bind only to `127.0.0.1`; do not accept a network-wide host flag. No authentication, database, hosting, or external assets.
- Use the standard library HTTP server and standard-library multipart form parsing; do not rely on the removed `cgi` module so Python 3.9 through 3.13+ works.
- Server-render simple web UI pages with inline CSS, no JavaScript, and no external resources. Uploaded CSV handling stays in memory for the request; nothing is written except the generated report files.
- Use the default JSON policy config (`config.json`) with no browser-side policy editor. The home page shows the effective As-of Date (override if supplied, then configured `as_of_date`, then local run date) and an optional override field. Validation failures show plain-English errors without tracebacks and leave existing output untouched.

### Proposed routes

| Route | Behavior |
|---|---|
| `GET /` | Upload form: one CSV file input, effective As-of Date display, optional As-of Date override, Generate button. |
| `POST /generate` | Parse the multipart upload and override, run the shared generation path, then render the results view with Run Summary, validation errors when blocked, and links to the Index and each manager page. Successful zero-row Exports still produce an Index link and no manager links. |
| `GET /output/<YYYY-MM-DD>/<filename>.html` | Serve generated tool HTML from the configured output tree for link navigation. Use strict path containment and filename validation; never expose arbitrary files, directory listings, or files outside the date folder. |

The generated `index.html` and manager pages keep their existing standalone HTML contract and relative links; the web UI links to them through the local output route. The results view's Run Summary is rendered from the shared service result, while blocking validation errors are shown in the response instead of links.

## Test seams

Existing seams stay in place:

1. CLI boundary (end-to-end)
2. Export ingestion
3. Policy evaluation
4. HTML rendering

Add Seam 5: **HTTP/web boundary**. Start the real local server on a loopback ephemeral port against temporary config/output paths, send real HTTP requests, and assert response status, rendered HTML, links resolving to generated Index/manager pages, validation error views, no traceback, untouched files on failure, local-only/static-file containment, and large-upload behavior. Keep the existing CLI boundary and seam suites passing unchanged alongside the new web tests.

## Ticket graph and sequencing notes

The README ticket (#13) stays unmerged while the web interface is built; its quickstart, workflow, privacy/local-only notes, and README acceptance test must be revised to make the web app primary and document the CLI as a fallback. The final submission ticket (#15) covers web evidence and the updated write-up. The messy-export audit ticket (#14) remains compatible because the CLI/core behavior is preserved.
