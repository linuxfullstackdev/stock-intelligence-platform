# Contributing to Stock Intelligence Platform

This guide defines the repository governance, contribution workflow, and human/AI-agent responsibilities for the **Stock Intelligence Platform (SIP)**.

- **Repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform
- **Jira project:** [Stock Intelligence Platform (SIP)](https://linuxfullstackdev.atlassian.net/jira/software/projects/SIP/boards)

---

## 1. Sources of truth and Jira-only task policy

- **Jira (`SIP`)** is the canonical source of truth for task planning, ownership, dependencies, status, and acceptance tracking.
- **GitHub** is the source of truth for source code, branches, commits, pull requests, code reviews, and CI results.
- **Repository documentation** ([MASTER_BLUEPRINT.md](MASTER_BLUEPRINT.md), [AGENTS.md](AGENTS.md), [docs/requirements/](docs/requirements/OPEN_DECISIONS.md), and [docs/planning/](docs/planning/CHECKPOINT.md)) is the canonical source of truth for product scope, architecture decisions (ADRs), and engineering standards.

### Jira-only issue policy

Do not create new task items or maintain a second task board in GitHub Issues. Because Jira is the canonical task-management system, this repository does **not** use GitHub issue templates for task tracking. Historical GitHub Issues (`#1`–`#49`) remain cross-referenced in [TASK_TRACKER.csv](docs/planning/TASK_TRACKER.csv) and Jira descriptions for traceability only.

---

## 2. Human contributor workflow

1. **Inspect context:** Read [MASTER_BLUEPRINT.md](MASTER_BLUEPRINT.md), [AGENTS.md](AGENTS.md), [docs/planning/CHECKPOINT.md](docs/planning/CHECKPOINT.md), [docs/planning/JIRA_WORKFLOW.md](docs/planning/JIRA_WORKFLOW.md), and the target Jira issue (`SIP-XX`).
2. **Verify readiness:** Confirm upstream dependencies and check [OPEN_DECISIONS.md](docs/requirements/OPEN_DECISIONS.md) and ADRs. Do not bypass unresolved product-owner decisions.
3. **Start work in Jira:** Transition the Jira issue to `In Progress`.
4. **Create a scoped branch:** Branch from `main` using the Jira key (see Section 4). Work on one Jira task per branch.
5. **Implement and validate:** Add scoped changes, automated tests (normal, boundary, invalid-input, and failure cases), and documentation updates. Run all relevant checks and capture exact commands and results.
6. **Open a pull request:** Push your branch and open a PR targeting `main` using [.github/pull_request_template.md](.github/pull_request_template.md) and a `[SIP-XX]` title.
7. **Review and acceptance:** Address review feedback and CI checks. Leave the Jira issue in `In Progress` until independent review (where required) and product-owner acceptance are completed.

---

## 3. AI-agent contribution workflow

AI coding agents must follow [AGENTS.md](AGENTS.md), [MASTER_BLUEPRINT.md](MASTER_BLUEPRINT.md), and [docs/planning/JIRA_WORKFLOW.md](docs/planning/JIRA_WORKFLOW.md):

1. Read `AGENTS.md`, `MASTER_BLUEPRINT.md`, `CONTRIBUTING.md`, `docs/planning/CHECKPOINT.md`, `docs/planning/JIRA_WORKFLOW.md`, `docs/planning/TASK_TRACKER.csv`, relevant ADRs, and the assigned Jira issue (`SIP-XX`) before editing anything.
2. Inspect repository state first and confirm dependencies, impacted files, risks, and planned tests.
3. Preserve requirements labelled **Agreed**; never silently settle **Proposed** or **Open decision** items.
4. Implement only the approved single-task scope. Never fabricate market data, citations, or test outputs, and never commit secrets or private data.
5. Update `docs/planning/CHECKPOINT.md` and `docs/planning/TASK_TRACKER.csv` when task progress or evidence changes, keeping Jira status terminology (`To Do`, `In Progress`, `Done`).
6. Open a PR on a `SIP-XX` branch using `.github/pull_request_template.md` and stop for review.

### Agent boundaries

- Agents **may** inspect code, implement approved scope, run tests, update docs/trackers as `In Progress`, and open pull requests.
- Agents **must NOT** merge pull requests, submit a GitHub approval review, approve their own work, mark Jira issues `Done`, or resolve open product/architecture decisions without owner approval.

---

## 4. Branch, commit, and pull request conventions

### Branch naming

Include the Jira key in every branch name, normally one branch per Jira task:

- `feature/SIP-14-short-description`
- `fix/SIP-28-correct-null-metric-handling`
- `docs/SIP-16-repository-governance`
- `chore/SIP-XX-short-description` or `test/SIP-XX-short-description` (when appropriate)

### Commit messages

Include the Jira key in every commit message (repeat it on every commit for the task). Preferred format:

```text
SIP-16: align repository governance documentation
```

### Pull request titles and descriptions

- **Title:** Start every PR title with `[SIP-XX]`, e.g. `[SIP-16] Complete repository governance standards`.
- **Body:** Use [.github/pull_request_template.md](.github/pull_request_template.md) and include both the Jira issue key and clickable URL (`https://linuxfullstackdev.atlassian.net/browse/SIP-XX`).

### Jira issue linkage

Including `SIP-XX` in branch names, commit messages, and PR titles enables the **GitHub for Jira** integration to display linked development activity in Jira's Development panel. Always include the full Jira issue URL in the PR description as explicit fallback traceability.

---

## 5. Project label taxonomy (Jira `SIP`)

Task categorization labels are maintained in Jira:

- **Phase:** `phase-0` through `phase-10`
- **Priority:** `priority-p0`, `priority-p1`, `priority-p2`
- **Task ID:** `task-<id>` (e.g., `task-a1` through `task-m4`)
- **Integration / temporary tests:** `integration-test`, `github-jira`, `temporary` (used only for non-product verification items such as `SIP-62`)

---

## 6. Handling blocked tasks

Jira uses a three-status workflow: `To Do`, `In Progress`, and `Done`. Do **not** invent or add a separate `Blocked` status in Jira or `TASK_TRACKER.csv`.

When work cannot proceed due to an unresolved dependency, open decision, or missing access:

1. Leave the Jira issue in its current status (`To Do` or `In Progress`).
2. Add a Jira comment beginning with `Blocked:` describing the exact missing dependency, decision, or access needed.
3. Note the blocker in [docs/planning/CHECKPOINT.md](docs/planning/CHECKPOINT.md) if relevant to active phase tracking.

---

## 7. Testing, review, and Definition of Done

### Testing and engineering safeguards

- Include tests for normal, boundary, invalid-input, and failure cases.
- Use decimal-safe arithmetic for financial values and document formulas, units, periods, rounding, and null/zero handling.
- Preserve provider/source, publication/event timestamp, ingestion timestamp, adjustment basis, and freshness metadata; never mix EOD, delayed, live, or synthetic data silently.
- Validate filter fields/operators against allowlists and parameterize all database queries.
- For UI work, cover loading, empty, stale, partial, and error states.
- Only report commands and tests as passing if actually run after the final edit and observed to pass.

### Review and approval responsibilities

Keep these three governance steps distinct:

1. **GitHub formal approval:** A GitHub PR `Approve` review from a different collaborator with appropriate repository permissions (GitHub does not allow a PR author — including a solo owner — to approve their own PR).
2. **Independent technical review:** An objective code, financial-calculation, data-integrity, or security review by an independent collaborator or an independent AI reviewer (e.g., ChatGPT, Claude, or another independent model/specialist). **Never describe an independent AI review as a formal GitHub approval.**
3. **Product-owner acceptance:** The final acceptance decision recorded in Jira (`Done`) after acceptance criteria, tests, and review evidence are verified.

Two valid review paths apply depending on repository staffing:

- **Path A — Team workflow:**
  - A different GitHub collaborator with appropriate repository permissions performs the formal GitHub review (`Approve`).
  - Required CI checks must pass.
  - High-risk financial calculations, data-integrity logic, and security/authorization changes still require independent specialist/second-model review ([MASTER_BLUEPRINT.md](MASTER_BLUEPRINT.md) Section 8).
  - Required product-owner acceptance is recorded in Jira before completion (`Done`).
- **Path B — Solo-owner workflow (single GitHub account, e.g. `linuxfullstackdev`):**
  - The PR author cannot formally approve their own PR in GitHub.
  - An independent technical review must be performed using ChatGPT, Claude, or another independent reviewer (preserving all financial, security, and quality review standards).
  - Record the independent review findings and their resolution in the PR conversation.
  - Required CI/validation checks must pass.
  - The owner may merge only if repository branch protection and required checks permit it.
  - The product owner records acceptance in Jira (`Done`).
  - Do not describe an independent AI review as a formal GitHub approval.

Agents must **not** merge pull requests, submit approval reviews, or approve their own work, and **only the product owner moves a Jira task to `Done`**.

### Definition of Done

A task is **Done** only when all criteria in [MASTER_BLUEPRINT.md](MASTER_BLUEPRINT.md) Section 10 and [AGENTS.md](AGENTS.md) are met: acceptance criteria verified, automated tests passing, provenance/financial/security/UI-state requirements satisfied where applicable, documentation and tracker evidence updated, no secrets or unrelated changes present, and product-owner acceptance recorded in Jira.