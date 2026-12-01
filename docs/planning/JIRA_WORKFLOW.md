# Jira and GitHub workflow

**Jira project:** [Stock Intelligence Platform (SIP)](https://linuxfullstackdev.atlassian.net/jira/software/projects/SIP/boards)
**GitHub repository:** https://github.com/linuxfullstackdev/stock-intelligence-platform

Jira is the source of truth for delivery planning and task status. GitHub is the source of truth for source code, branches, commits, pull requests and CI.

## 1. Work item lifecycle

Use the Jira Kanban statuses:

| Jira status | Meaning | When to use |
|---|---|---|
| To Do | Not started / waiting | Task is ready or queued; dependencies may still need owner review |
| In Progress | Active implementation | A developer or AI coding agent has started work |
| Done | Accepted and complete | Acceptance criteria, tests and evidence have been reviewed |

Do not move an issue to Done merely because a PR is open or code has been generated. The product owner reviews the evidence before completion.

If work cannot proceed, leave the issue in its current status and add a Jira comment beginning **Blocked:** with the dependency, decision or access needed. This project currently uses a simple three-status workflow; do not invent a separate Blocked status without changing the workflow deliberately.

## 2. Branch naming

Every implementation branch must include the Jira key:

`feature/SIP-14-short-description`
`fix/SIP-28-correct-null-metric-handling`
`docs/SIP-15-architecture-decisions`

Use the actual issue key in place of the examples. One branch should normally address one Jira task.

## 3. Commit messages

Include the Jira key in every commit message:

`SIP-14 Add product requirements baseline`

For multiple commits on one task, repeat the key in each commit.

## 4. Pull request titles and descriptions

Start every PR title with the Jira key:

`[SIP-14] Add product requirements baseline`

Use the PR template in `.github/pull_request_template.md`. Include the Jira issue URL in the PR description. Keep PRs scoped to one task where practical.

## 5. Pull request lifecycle

1. Move the Jira task to **In Progress** when implementation begins.
2. Create a branch containing the Jira key.
3. Commit with the Jira key in each commit message.
4. Open a PR whose title starts with `[SIP-XX]`.
5. Review CI, tests, acceptance criteria and evidence.
6. Merge only after required review and checks pass.
7. The product owner moves the Jira task to **Done** after acceptance.

Do not rely on a PR being merged to prove product acceptance. Jira status is updated only after the acceptance gate.

## 6. Connect GitHub to Jira

Install and configure the official **GitHub for Jira** app for this Jira site and grant it access to the `linuxfullstackdev/stock-intelligence-platform` repository. In Jira, open **Apps → Explore more apps** (or the Atlassian Marketplace), search for **GitHub for Jira**, install it, then follow its repository connection flow. In GitHub, approve the app installation and select only the repository above unless broader access is intentionally required.

After installation, verify on a Jira issue that its Development panel shows the linked branch, commits and pull request. The issue key must be present in branch names, commit messages and PR titles for reliable matching.

If the app is not available in the Jira Free plan or the site administrator cannot install it, continue using the explicit Jira issue URL in the PR description. The naming convention remains useful and the relationship remains traceable.

## 7. AI coding agent handoff

Every AI coding agent prompt must include:
- Jira task key and issue URL.
- Task objective, acceptance criteria and dependencies.
- Repository and target branch.
- Instruction to work only on that task.
- Required tests and evidence.
- Instruction to include the Jira key in branch, commits and PR title.

The agent must not mark the Jira issue Done. It should report the PR URL, commit SHA, tests actually run, results, limitations and acceptance criteria not yet met.

## 8. Source-of-truth rule

- Jira: task status, priority, dependencies, ownership, acceptance and delivery tracking.
- GitHub: code, branch, commit, PR, review and CI evidence.
- Do not maintain a second independent task board in GitHub Issues.
