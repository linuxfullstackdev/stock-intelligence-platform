# Jira and GitHub workflow

**Jira project:** [Stock Intelligence Platform (SIP)](https://linuxfullstackdev.atlassian.net/jira/software/projects/SIP/boards)  
**GitHub repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform  
**Contribution guide:** [CONTRIBUTING.md](../../CONTRIBUTING.md)

Jira is the source of truth for delivery planning, task ownership, dependencies, and status. GitHub is the source of truth for source code, branches, commits, pull requests, and CI.

## 1. Work item lifecycle

Use only the Jira three-status workflow across Jira, [TASK_TRACKER.csv](TASK_TRACKER.csv), and [CHECKPOINT.md](CHECKPOINT.md):

| Jira status | Meaning | When to use |
|---|---|---|
| `To Do` | Not started / waiting | Task is queued or waiting on upstream dependencies or owner decisions |
| `In Progress` | Active implementation | A developer or AI coding agent has started work or a PR is open for review |
| `Done` | Accepted and complete | Definition of Done, tests, review, and product-owner acceptance are complete |

Do not move an issue to `Done` merely because a PR is open, merged, or code has been generated. The product owner reviews the evidence before completion. See [MASTER_BLUEPRINT.md](../../MASTER_BLUEPRINT.md) Section 10 and [AGENTS.md](../../AGENTS.md) for the full Definition of Done.

If work cannot proceed, leave the issue in its current status (`To Do` or `In Progress`) and add a Jira comment beginning **Blocked:** with the dependency, open decision, or access needed. Do not invent a separate `Blocked` status.

## 2. Branch naming

Every implementation branch must include the Jira key:

- `feature/SIP-14-short-description`
- `fix/SIP-28-correct-null-metric-handling`
- `docs/SIP-16-repository-governance`
- `chore/SIP-XX-short-description` or `test/SIP-XX-short-description` (when appropriate)

Use the actual issue key in place of the examples. One branch should normally address one Jira task.

## 3. Commit messages

Include the Jira key in every commit message (preferred format `SIP-XX: <summary>`):

`SIP-16: align repository governance documentation`

For multiple commits on one task, repeat the key in each commit.

## 4. Pull request titles and descriptions

Start every PR title with the Jira key in brackets:

`[SIP-16] Complete repository governance standards`

Use the PR template in [`.github/pull_request_template.md`](../../.github/pull_request_template.md). Include the Jira issue key and clickable URL in the PR description. Keep PRs scoped to one task where practical.

## 5. Pull request lifecycle and approvals

1. Move the Jira task to `In Progress` when implementation begins.
2. Create a branch containing the Jira key.
3. Commit with the Jira key in each commit message.
4. Open a PR whose title starts with `[SIP-XX]`.
5. Run required CI/validation checks and complete review using the applicable path ([CONTRIBUTING.md](../../CONTRIBUTING.md)):
   - **Path A — Team workflow:** A different GitHub collaborator with appropriate repository permissions submits the formal GitHub approval, required CI checks pass, high-risk financial/security changes receive independent specialist review, and product-owner acceptance is recorded in Jira.
   - **Path B — Solo-owner workflow (`linuxfullstackdev` as sole PR author):** Because GitHub does not allow a PR author to approve their own PR, obtain an independent technical review (e.g., via ChatGPT, Claude, or another independent reviewer), record review findings and their resolution in the PR conversation, ensure required CI/validation checks pass, and merge only if branch protection and required checks permit it. Never describe an independent AI review as a formal GitHub approval.
6. Agents must not submit an approval review, approve their own work, or merge PRs.
7. Only the product owner records acceptance and moves the Jira task to `Done`.

Keep **GitHub formal approval**, **independent technical review**, and **product-owner acceptance** distinct. Do not rely on a PR being merged to prove product acceptance; Jira status transitions to `Done` only after the acceptance gate.

## 6. Connect GitHub to Jira

The official **GitHub for Jira** app connects this Jira site to `linuxfullstackdev/stock-intelligence-platform`. Including the Jira key in branch names, commit messages, and PR titles surfaces linked development activity in Jira's Development panel.

Always retain the explicit Jira issue URL in the PR description so traceability remains intact even if the Development panel is unavailable or delayed.

## 7. AI coding agent handoff

Every AI coding agent prompt must include:
- Jira task key and issue URL.
- Task objective, acceptance criteria, and dependencies.
- Repository and target branch.
- Instruction to work only on that task and follow [AGENTS.md](../../AGENTS.md) and [CONTRIBUTING.md](../../CONTRIBUTING.md).
- Required tests and acceptance evidence.
- Instruction to include the Jira key in branch, commits, and PR title.

The agent must not submit an approval review, approve its own work, merge PRs, or mark the Jira issue `Done`. It must report the PR URL, branch name, commit SHA, changed files, commands/tests actually run and results, limitations, and any unresolved acceptance criteria.

## 8. Source-of-truth and Jira-only issue policy

- **Jira (`SIP`):** Task planning, ownership, dependencies, status (`To Do`, `In Progress`, `Done`), and acceptance tracking. Label taxonomy (`phase-*`, `priority-p*`, `task-*`) is maintained in Jira (see [CONTRIBUTING.md](../../CONTRIBUTING.md)).
- **GitHub:** Source code, branches, commits, pull requests, reviews, and CI evidence.
- **Jira-only policy:** Do not create new task issues or maintain a second independent task board in GitHub Issues, and do not add GitHub issue templates for project task tracking. Historical GitHub Issues (`#1`–`#49`) remain linked for traceability only.