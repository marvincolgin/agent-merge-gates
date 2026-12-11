# agent-merge-gates

The rule my AI agents follow before a pull request merges, and a small read-only tool that checks a PR against it.

I build software with AI agents. Claude Code writes most of the changes, GitHub Copilot reviews every pull request, and an orchestrator agent merges. I'm not in the routine merge path. That only works if "ready to merge" means the same thing every time, so the rule is written down and an agent can check it.

- [POLICY.md](POLICY.md) is the rule: five gates in order, one deeper review for risky changes, when a person gets asked, and a checklist for the PR body.
- [check_gates.py](check_gates.py) reads a PR and reports which gates it meets.

## The five gates

1. A light Copilot review on the PR's current head commit.
2. Every comment fixed, answered with a reason, or moved to an issue, and every thread resolved.
3. A second light review on the new head that finds nothing.
4. CI green on that head, out of draft, no conflicts.
5. Merge pinned to the head commit that was checked, so a push after review can't slip in.

Any new commit reopens gates 1 to 4. Changes that touch money, security, production data or several components get exactly one deeper review on top. A person is asked only when a PR would need a second deeper review, and then once.

## Why these gates

- **Pinned to the head.** Agents push fast. A review or a green build on an older commit says nothing about the code being merged.
- **A confirming round.** Fixing review findings is new code. The second review checks the fixes, not just the original change.
- **Answered, not ignored.** A comment can be declined, but the reason has to be written down where the next agent will find it.
- **No hand checks.** If merging waits for a person to click through a screen, the person becomes the bottleneck. Verification has to be something an agent can run.
- **Build at the head for compiled products.** CI that only runs static checks doesn't prove the product compiles. I added this gate after changes merged with "build not run" and failed a beta qualification.

## Check a PR

Needs Python 3.9+ and the [GitHub CLI](https://cli.github.com/) signed in.

```
python check_gates.py owner/repo 123
```

```
#123 Add retry to upload
head 4f9c...e21a
  [x] 1 review on head           1 Copilot review(s) on head, efforts: Lite
  [x] 2 comments addressed       all 3 thread(s) resolved
  [ ] 3 confirming review clean  latest review on head had 2 finding(s), now resolved; request another review to confirm
  [x] 4 CI green, mergeable      checks green, out of draft, no conflicts
  [ ] 5 pinned merge             blocked by the gates above
not ready
```

Add `--json` for machine-readable output. It exits 0 when every gate passes and 1 when any fails, so an orchestrator can use it before merging. It never merges or comments; when the PR is ready it prints the pinned `gh pr merge` command.

It doesn't check the deeper-review triggers or the build-at-head record. Those depend on what a change touches and where your builds run, so they stay in the PR body checklist.

## Tests

```
python -m unittest
```

## License

MIT
