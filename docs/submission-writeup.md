# Submission write-up

This repository builds the weekly Stuck List tool for the Office Manager at the 60-person home services company. It reads one Discovered Export CSV and produces a self-contained Office Manager Index plus one HTML Stuck List for each Hiring Manager with at least one Stuck Application.

## Primary interface and CLI fallback

The local web app is the primary interface. The Office Manager runs `python -m stuck_report.web` or double-clicks `start_app.bat` on Windows. The command starts a server on `127.0.0.1`, opens the browser, and shows one upload form. The form displays the effective As-of Date and accepts an optional ISO override. After the Office Manager uploads the CSV and clicks Generate, the results view shows the Run Summary, validation errors in plain English when the run is blocked, and links to `index.html` and every generated Hiring Manager page. The generated pages keep their relative links and the existing self-contained HTML contract.

The CLI remains a supported internal and fallback entry point: `python -m stuck_report EXPORT [--config PATH] [--out DIR] [--as-of YYYY-MM-DD]`. It uses the same shared generation path as the web app, so policy, config validation, date parsing, Exceptions, Data Notes, HTML rendering, and safe regeneration behave the same in both interfaces. The web boundary adds upload parsing, validation views, and local output serving.

## Local-only privacy

Candidate data stays on the Office Manager's machine. The server binds only to loopback `127.0.0.1` and rejects a network host flag. The app uses only the Python 3.9+ standard library, with no hosting, authentication, database, upload persistence, temporary upload storage, external assets, or external network requests. Uploaded CSV bytes are processed in memory for that request; the only files written are the generated Index and Stuck List HTML files. Request bodies and CSV content are not logged, and URLs contain only the As-of Date and generated slug filenames. The output route serves only generated HTML files carrying the generator marker inside the configured date folder and returns 404 for anything else.

## Why HTML output

V1 output is self-contained HTML with inline CSS, simple semantic tables, and no external files or links. The Index and web app use no JavaScript. Each Hiring Manager page includes one small inline script for the Copy Stuck List button, which copies the formatted table for Gmail or Outlook. The Office Manager's workflow is to review data problems on the Index and paste each manager's table into an email. A self-contained page opens offline in any browser, needs no installation, and keeps table borders, columns, and blank cells readable when copied into those clients. The trade-off is that HTML is not itself an email, so the Office Manager still copies one table per manager into a message. Mail-client-specific `.eml` drafts would add OS and client variability, and plain-text drafts would lose the table layout; both are deferred to future work.

## Interview Scheduled stays stale-stuck

`Interview Scheduled` becomes stuck after more than 7 days in status because the Export has no interview-date column. The tool cannot distinguish a future scheduled interview from a scheduling record that was never updated, so it follows the status-age rule and asks the Hiring Manager to confirm the interview took place and update the status. Changing that behavior is a config change, not a code change.

## What I would build next

- Plain-text email drafts and `.eml` drafts for each Hiring Manager, with an explicit manager-to-email mapping.
- An interview-date column or a Discovered integration so `Interview Scheduled` can distinguish upcoming interviews from overdue records.
- Scheduled Monday runs and week-over-week history if the customer wants trends instead of one independent snapshot.
- Customer-editable status policy and column mapping in the web UI, while keeping the JSON config as the source of truth.
- A small review checklist on the Index for Exceptions so the Office Manager can mark items resolved.

## Reuse across other customers

The reusable part is the core pipeline: header-name CSV ingestion, date parsing, policy evaluation, exception and data-note reporting, deterministic HTML rendering, and safe regeneration. Each customer can supply their own `config.json` for stale threshold, immediate and stale statuses, and Suggested Next Actions. For wider reuse, the next step is a per-customer config layer for Export column names, status vocabulary, date formats, and manager email addresses. That keeps customer differences in configuration and ingestion adapters while the review, exception, and HTML output engine stays shared. The local web app, loopback privacy model, and generated HTML contract can ship unchanged to other customers who start from a weekly CSV Export.

## Definition of done and customer questions

The definition written before building is in `docs/definition-of-done.md`, with domain vocabulary in `GLOSSARY.md`. It records the Stuck policy table, calendar-day counting, the strict more-than-7 trigger, duplicate and conflict handling, missing-manager and missing-date rules, status authority over Assessment Score, supported date formats, the HTML decision, web UI decisions, and the customer questions and answers behind each decision. The open design questions section is empty; remaining choices were implementation details handled in spec #1.
