# Submission package

This repository contains the working tool and every submission artifact for the practical exercise. The tool is the weekly Stuck List generator for the Office Manager at the 60-person home services company.

## Run it

- Read [README.md](README.md) for the web-first quickstart, CLI fallback, config contract, output contract, privacy model, and test commands.
- On Windows, double-click [start_app.bat](start_app.bat) to start the local web app. It runs from the repository folder and passes optional flags through, for example `start_app.bat --no-browser --port 0`.
- The sample Export is [docs/practical-exercise-sample-export.csv](docs/practical-exercise-sample-export.csv). Use As-of Date `2026-11-30` to reproduce the sample run.
- Full test suite: `python -m unittest discover -s tests -v`.

## Submission artifacts


| Requirement                                         | Artifact                                                                                                                                                                                                                                                       |
| --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The result: repository with code and README         | [https://github.com/scaoile/discovered-exercise](https://github.com/scaoile/discovered-exercise), [README.md](README.md), [stuck\_report](stuck_report), [config.json](config.json), [start\_app.bat](start_app.bat)                                           |
| Definition of done and customer questions           | [docs/definition-of-done.md](docs/definition-of-done.md), [GLOSSARY.md](GLOSSARY.md)                                                                                                                                                                           |
| Half-page write-up                                  | [docs/submission-writeup.md](docs/submission-writeup.md)                                                                                                                                                                                                       |
| Evidence of normal, messy, large, web, and CLI runs | [docs/submission-evidence.md](docs/submission-evidence.md), [docs/messy-export-evidence.md](docs/messy-export-evidence.md), [docs/large-export-evidence.md](docs/large-export-evidence.md), [docs/ui-ux-redesign-evidence.md](docs/ui-ux-redesign-evidence.md) |
| Browser workflow screenshots                        | [docs/submission-screenshots](docs/submission-screenshots)                                                                                                                                                                                                     |
| Raw unedited agent session logs                     | [submission/session-logs/README.md](submission/session-logs/README.md)                                                                                                                                                                                         |
| Setup video and setup/contact answers               | [Setup video and contact answers](#setup-video-and-contact-answers)                                                                                                                                                                                            |


## Setup video and contact answers

The practical exercise asks for a 5 to 10 minute setup video and short answers about the setup and contact details. These items need the submitter's own recording and personal answers.


| Item                                                                        | Answer                                                                                                                  |
| --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Setup video link (Google Drive, Loom, or unlisted YouTube with link access) | TO DO (owner to add link)                                                                                               |
| Operating system used day to day                                            | Windows                                                                                                                 |
| Machine used to build (rough specs)                                         | Windows 11 Pro, ASRock B550M Pro4, AMD Ryzen 5 5500, 16 GB RAM, NVIDIA GeForce RTX 2070 SUPER                           |
| AI coding agents used                                                       | OpenCode                                                                                                                |
| Tools for running or coordinating several agents beyond the editor          | Orca for per-issue worktrees and agent workspaces, plus OpenCode subagents for delegated tasks such as read-only review |
| GitHub account                                                              | [https://github.com/scaoile](https://github.com/scaoile)                                                                |
| Personal website                                                            | [https://sanji-cl.vercel.app/](https://sanji-cl.vercel.app/)                                                            |
| X account                                                                   | None                                                                                                                    |


## Owner checklist before sending

- [ ] Record and link the 5 to 10 minute setup video.
- [ ] Confirm the repository URL or create the submission zip, and send it with the video link and answers.