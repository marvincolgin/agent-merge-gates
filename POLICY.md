# Merge gates for agent pull requests

This is the rule my AI agents follow before a pull request merges. Agents write the code, review requests go to GitHub Copilot, and an orchestrator agent merges. I am not a merge gate. My job is deciding what work matters and what evidence a change has to carry.

Copy it, change the names, and keep the order.

## Roles

- **Worker:** the agent that owns a PR. It requests reviews, answers every comment, resolves threads, and reports "ready, gates satisfied" with the checklist below. A worker does not merge.
- **Orchestrator:** the coordinating agent. It hands out work, checks what workers produce, and performs the merge.
- **Independent reviewer:** GitHub Copilot code review. An orchestrator's own review of a worker's PR is an extra check, never a replacement for Copilot.

## The gates, in order

Every PR, including docs-only and policy PRs:

1. **Light review on the current head.** Request a Copilot review at the lightest effort level on the PR's current head commit.
2. **Every comment addressed.** Each comment is fixed, answered with a reason, or moved to a follow-up issue when it is out of scope. Every thread is resolved.
3. **A second light review finds nothing.** After fixes, request another light review on the new head. It must come back with no findings. If it finds more, repeat 2 and 3. If the first review had no findings on the head being merged, it is its own confirmation. If the same finding survives three rounds, the orchestrator decides: fix it another way, move it to an issue, or close the PR.
4. **CI green on that head.** Every check that runs passes, there are no conflicts, and the PR is out of draft. If nothing runs for the change, record the manual or offline validation. Never say CI passed when none ran.
5. **Merge pinned to the verified head.** The orchestrator merges with the head commit it checked, so a push after review can't slip in:

   ```
   gh pr merge <n> --merge --match-head-commit <full head sha>
   ```

   Never use admin bypass, never force-push, never bypass branch protection.

**Any new commit reopens gates 1 to 4.** CI, the head pin and the confirming review are all checked again on the new head, with no exemption for whitespace or docs-only commits. Editing only the PR description doesn't change the head.

**No hand checks.** Agents never ask a person to click through a screen or eyeball a result before merging. If a behavior needs UI verification, an agent runs an automated or agent-driven UI test.

## One deeper review for risky changes

A PR that hits any trigger below gets exactly one deeper Copilot review on top of the light gates. Its findings go through gate 2, then a light review confirms the fix. When unsure, treat it as a trigger.

- **Money:** payments, licensing, invoicing, pricing, refunds, orders, anything that moves or records money.
- **Security-sensitive:** authentication, authorization, secrets handling, cryptography, input validation of untrusted data, security fixes.
- **Complexity:** more than one component or repository, or a large diff (about 600 changed lines of source or more, not counting generated files and fixtures).
- **Production data:** schema or data migrations, repair scripts, anything that rewrites or deletes production data.

Deeper reviews cost several times a light one, so the default is exactly one.

## When a person comes in

Only when a PR needs a second deeper review: the fix changed the risky logic substantially, or the confirming review found a new serious problem in it. The orchestrator sends one short message, once:

1. The PR and which trigger applies.
2. What the deeper review found, in plain words, with severity.
3. What was fixed and what is still open.
4. Why another deeper review is needed.
5. Options with a recommendation: one more deeper review, merge and track the rest in an issue, or rework or close.
6. What happens with no reply: the PR stays held. Nothing else is blocked, and nobody asks again.

The answer is a decision, not a merge. The orchestrator still merges.

## Compiled products: build at the head before merge

If static checks in CI don't build the product, a passing CI says nothing about whether it compiles. I learned that when a beta qualification failed on changes that had merged with "build and live tests: not run".

For a PR that touches source, project or build files:

1. **Full release build at the PR's head commit**, with the compiler's warning census passing. A skipped census is not a pass.
2. **Live functional run** of the tests for every area the PR touches, against a scratch build made in the same job. No new failures. A failure that also fails on the main branch is named with its issue.

Both results go in the PR body with the head commit they ran on. A later commit can reuse them only if it changes Markdown and nothing else. If no build machine is available, the PR waits; that's not a reason to merge.

## What this rule doesn't change

Removing the person as a merge gate doesn't remove these limits: no secrets or real customer data in repositories, logs or PRs; production changes and privilege changes still need the owner's approval (merge authority is not deploy authority); no destructive git actions; a recorded hold stays until it's released; review budget stays the owner's decision.

## PR body checklist

Paste this into every PR body and keep it current. Tick a line only for the current head.

```
Merge gates
- [ ] Light Copilot review requested and landed on the current head
- [ ] Every comment fixed, answered with a reason, or tracked in an issue; threads resolved
- [ ] Second light review on the current head: zero findings (or the first had none)
- [ ] CI green on the current head (or no checks run: validation recorded); no conflicts; out of draft
- [ ] Deeper-review trigger (money, security, complexity, production data)? none | <category> -> one deeper review done, findings addressed
- [ ] Needs more than one deeper review? no (if yes: one escalation message)
- [ ] Compiled product? no | yes -> build at head: <job>, census passed 0 skipped; live: <n> passed / <n> failed
- [ ] Merged by the orchestrator, pinned to the head
```
