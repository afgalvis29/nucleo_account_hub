# NÚCLEO — Account Data Hub

![Before and after](docs/portada.png)

> One front door to **create, update and track** every customer account: request intake, validation, bulk-load file generation, load-error triage, SQLite history and a self-service status page for the team.

## Impact

| KPI | Before | After |
|---|---|---|
| Time per bulk load (prepare → validate → fix → load) | 1–2 h | **15 min (−85 %)** |
| Changes with a recorded before/after | ~0 % | **100 %** |
| Requests tracked from intake to load | e-mail threads | **ID per request + status page refreshed hourly** |
| Rejected records recovered | re-done by hand | **auto-triaged by cause and retried when the cycle opens** |
| Duplicate-billing control | reactive (complaints) | **weekly, preventive** |
| Tools unified | 3 separate flows | **1 menu, 1 database** |
| Address proposals accepted on human review | — | **99.9 %** |

**Why it matters.** Before NÚCLEO, every bulk update was hand-built: text files edited in Notepad, trial-and-error until
the billing system accepted them, and no record of what had actually changed. Records were lost and nobody could say
which accounts were updated. NÚCLEO turned that into a governed pipeline with full traceability.

## What it does
- **Request intake (web form → JSON → review):** any area submits a request with a template; each one gets an ID, is validated
  column by column and becomes a ready-to-load file. Requesters see their status on a self-service page.
- **Rules engine:** applies every rule the target system enforces (field formats, class codes, cycle locks, open cases,
  outstanding balances) *before* loading, so the load is accepted the first time.
- **Load-error triage:** reads the system's error file, separates "blocked for now" from "wrong data" and schedules the
  retry for the date each billing cycle opens (calendar-driven).
- **Weekly data-quality jobs:** direct-vs-joint duplicate detection, missing operational data, address standardization.
- **History & reporting:** SQLite database with the before/after of every field, per-process reports, an Excel
  consolidated view for the team and a read-only SQL console with examples.
- **Notifications:** e-mail drafts to requesters and partner teams at each hand-off.

```mermaid
flowchart LR
  A[Web form / Excel request] --> B[Validate + rules engine]
  B --> C[Bulk-load file]
  C --> D{{Target system}}
  D -->|error file| E[Triage: data error vs. blocked cycle]
  E -->|cycle opens| C
  D --> F[(SQLite history)]
  F --> G[Status page · reports · SQL]
```

## KPIs this unlocks
First-time load acceptance rate · requests in backlog by age · records pending per billing cycle · duplicates detected
per week · data completeness per field.

## Run it
```bat
instalar.bat          :: creates an isolated virtual environment (first time only)
NUCLEO.bat              :: opens the menu
```
Copy `config_ejemplo.py` to `config.py` and point it to your folders.
> This repository contains the sanitized core engine; some newer modules described above are summarized rather than included.
Tests: `python -m pytest -q`

---

## About this repository
Built by **Andrés Felipe Galvis** (Industrial Engineer · Data Analyst & Automation Lead) for the commercial area of a
regulated public-services company, and published in **sanitized form with the employer's permission**: no company names,
no customer data, no credentials. Every account number, e-mail and figure in the code is synthetic. Code comments and
the console menu are in Spanish (the team's language); a Spanish write-up is in [`docs/README.es.md`](docs/README.es.md).

**Design principles used across all my tools:** drafts, never auto-send · never edit the original files ·
every run leaves an audit trail · doubtful values are flagged for a human, not guessed.

📫 [LinkedIn](https://linkedin.com/in/andresgalvis99) · [All projects](https://github.com/afgalvis29)
