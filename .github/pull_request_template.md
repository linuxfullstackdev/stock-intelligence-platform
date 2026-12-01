## Jira issue

<!-- Required: replace SIP-XX with the Jira issue key and full URL. -->
SIP-XX — https://linuxfullstackdev.atlassian.net/browse/SIP-XX

## Summary of changes

<!-- Describe what changed and why. Confirm this PR addresses one scoped Jira task (or explain why it spans multiple tasks) and contains no unrelated changes. -->

## Files or components changed

<!-- List modified, added, or removed files or modules. -->

## Testing performed and results

<!-- Include exact commands run after the final edit and their observed results. Do not claim checks that were not run. -->
- [ ] Normal, boundary, invalid-input, and failure tests added or updated (where applicable).
- [ ] Relevant automated tests and checks executed and observed passing (`N/A` only for pure documentation changes if no checks apply).

Commands and results:
```text
<command> -> <observed result>
```

## Domain-specific validation (mark N/A if not applicable)

### Security and authentication test coverage
- [ ] Authorization, user isolation, input validation, parameterized queries, and secret/PII hygiene verified (or `N/A`).

### UI state coverage
- [ ] Loading, empty, stale, partial, and error states covered and accessible (or `N/A`).

### Financial calculation review
- [ ] Formulas, units, periods, decimal-safe arithmetic, rounding, null/zero handling, corporate actions, and data provenance/timestamps verified (or `N/A`).

### Independent security / financial review
- [ ] Second-model or independent specialist review completed for high-risk financial or security changes (or `N/A`).

## Risks, limitations, and follow-up work

<!-- Document known limitations, unresolved open decisions, migration/rollout notes, or follow-up Jira tasks. -->

## Definition of Done checklist

- [ ] Branch name includes the Jira key (e.g., `feature/SIP-XX-short-description` or `docs/SIP-XX-short-description`).
- [ ] PR title starts with `[SIP-XX]` (e.g., `[SIP-XX] Short summary`).
- [ ] Every commit message includes the Jira key (`SIP-XX`).
- [ ] No secrets, credentials, unlicensed data, or private user/portfolio data included.
- [ ] Scope adheres to `MASTER_BLUEPRINT.md` (Section 10 DoD), `AGENTS.md`, `CONTRIBUTING.md`, and `docs/planning/JIRA_WORKFLOW.md`.
- [ ] `docs/planning/CHECKPOINT.md` and `docs/planning/TASK_TRACKER.csv` updated where task status or evidence changed (never marked `Done` by an agent).

## Review and approval expectations

Keep **GitHub formal approval**, **independent technical review**, and **product-owner acceptance** distinct:

- **Path A — Team workflow:** A different GitHub collaborator with repository permissions submits formal GitHub approval, required CI checks pass, high-risk financial/security changes receive independent specialist review, and the product owner records acceptance in Jira (`Done`).
- **Path B — Solo-owner workflow (`linuxfullstackdev`):** The PR author cannot formally approve their own PR in GitHub. Obtain an independent technical review (e.g., via ChatGPT, Claude, or another independent reviewer), record review findings and their resolution in the PR conversation, ensure required CI/validation checks pass, and merge only if branch protection and required checks permit it. **Do not describe an independent AI review as a formal GitHub approval.**
- Agents must **not** merge pull requests, submit an approval review, approve their own work, or mark Jira tasks `Done`. Only the product owner records acceptance and moves Jira status to `Done`.