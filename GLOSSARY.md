# Stuck Candidates

The domain language for the weekly applicant review: turning the weekly Discovered export into per-Hiring-Manager stuck lists.

## Applications and people

**Candidate**:
A person looking for work, identified by their email address. A **Candidate** may have more than one **Application**.
_Avoid_: Applicant (use only when quoting the customer), contact, person

**Application**:
A **Candidate**'s pursuit of one **Job Title**, identified by the combination of email address and **Job Title**.
_Avoid_: Row, record, submission, candidate

**Job Title**:
The role an **Application** is for.
_Avoid_: Position, job, role

**Hiring Manager**:
The person responsible for a **Job Title** who receives a **Stuck List**. The **Hiring Manager** comes from the **Export**; it is not inferred from **Job Title** unless an explicit mapping exists.
_Avoid_: Manager, owner, recruiter

**Office Manager**:
The customer-side person who runs the tool, reviews **Exceptions**, and sends each **Hiring Manager** their **Stuck List**.
_Avoid_: Admin, operator, user

## Weekly export

**Export**:
The weekly CSV snapshot containing current **Applications**.
_Avoid_: File, data dump

**Status**:
The current workflow stage of an **Application** (for example `New candidate`, `Send Assessment`, `Assessment Completed`, `Interview Requested`, `Interview Scheduled`, `Offer Sent`, `Rejected`). **Status** is the authority on workflow position, not **Assessment Score**.
_Avoid_: Stage, state

**Status Date**:
The date an **Application** entered its current **Status**.
_Avoid_: Stage date, last updated

**Assessment Score**:
The assessment result recorded on an **Application**; it does not determine **Status** or whether an **Application** is stuck.
_Avoid_: Score (when ambiguous)

## Stuckness

**Stuck Application**:
An **Application** whose current **Status** is immediate-stuck or has exceeded the **Stale Threshold**. Customer-facing lists may call these "stuck candidates", but the unit is the **Application**, not the person.
_Avoid_: Stuck candidate, stuck person, overdue application

**Stuck Reason**:
The configured reason an **Application** is a **Stuck Application**: immediate-stuck status, stale status, or both.
_Avoid_: Why, flag, alert

**Immediate-stuck Status**:
A **Status** that makes an **Application** a **Stuck Application** as soon as it is current, regardless of elapsed days.
_Avoid_: Alert status, zero-day status

**Stale Threshold**:
The configured number of elapsed calendar days after which an **Application** in a non-terminal **Status** becomes a **Stuck Application**.
_Avoid_: Week limit, max age, timeout

**As-of Date**:
The reference date used to calculate elapsed days in **Status**.
_Avoid_: Today, export date

**Suggested Next Action**:
The configured action attached to a **Stuck Application**'s **Status**, intended for the **Hiring Manager** to carry out.
_Avoid_: Recommendation, task, todo

**Stuck List**:
The output prepared for one **Hiring Manager**, listing their **Stuck Applications** with **Stuck Reason**, days stuck, and **Suggested Next Action**.
_Avoid_: Report, email

## Data quality

**Exact Duplicate**:
An **Export** row identical to another row in every field.
_Avoid_: Duplicate candidate

**Conflict**:
Two or more rows for the same **Application** that disagree on **Status** or another field.
_Avoid_: Duplicate, duplicate candidate

**Exception**:
A row or **Application** that cannot be classified confidently because of missing or contradictory data (for example missing **Hiring Manager**, missing **Status Date**, ambiguous date, unknown **Status**, or a **Conflict**).
_Avoid_: Error, warning, bad row

**Data Note**:
A non-blocking observation for the **Office Manager** that does not change an **Application**'s classification, such as a status/score mismatch or an ignored extra column.
_Avoid_: Warning, error, exception

**Office Manager Index**:
The `index.html` overview that shows the **Run Summary**, **Exceptions**, and links to each **Stuck List**.
_Avoid_: Dashboard, admin page, report

**Run Summary**:
The output that reports what the tool processed, changed, and could not classify.
_Avoid_: Log, console output
