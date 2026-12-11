#!/usr/bin/env python3
"""Report which merge gates a GitHub pull request meets. Read-only.

    python check_gates.py owner/repo 123
    python check_gates.py owner/repo 123 --json

Needs the GitHub CLI (`gh`) signed in. It reads the PR, its Copilot reviews,
review threads and checks, and prints one line per gate (see POLICY.md). It
never merges, comments or changes anything. When every gate passes it prints
the pinned merge command for you or your orchestrator to run.

Exit code: 0 when every gate passes, 1 when any gate fails, 2 on a usage or
GitHub error.
"""

import argparse
import json
import re
import subprocess
import sys

COPILOT = "copilot-pull-request-reviewer"
EFFORT = re.compile(r"Review effort:\s*([A-Za-z]+)")

QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number title state isDraft mergeable headRefOid
      reviews(last: 100) {
        nodes { author { login } commit { oid } state body databaseId comments { totalCount } }
      }
      reviewThreads(first: 100) {
        nodes { isResolved comments(first: 1) { nodes { pullRequestReview { databaseId } } } }
      }
      commits(last: 1) { nodes { commit { statusCheckRollup { state } } } }
    }
  }
}
"""


def fetch(repo, number):
    owner, _, name = repo.partition("/")
    if not owner or not name:
        raise SystemExit("repo must be owner/name")
    cmd = ["gh", "api", "graphql", "-f", "query=" + QUERY,
           "-F", "owner=" + owner, "-F", "name=" + name, "-F", "number=%d" % number]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        sys.stderr.write(out.stderr)
        raise SystemExit(2)
    pr = json.loads(out.stdout)["data"]["repository"]["pullRequest"]
    if pr is None:
        raise SystemExit("no such pull request")
    return pr


def is_copilot(review):
    login = ((review.get("author") or {}).get("login") or "").lower()
    return login.startswith(COPILOT) or login == "copilot"


def effort(review):
    m = EFFORT.search(review.get("body") or "")
    return m.group(1).capitalize() if m else None


def evaluate(pr):
    """Turn the PR data into gate results. Pure, so it can be tested offline."""
    head = pr["headRefOid"]
    reviews = [r for r in pr["reviews"]["nodes"] if is_copilot(r)]
    on_head = [r for r in reviews if (r.get("commit") or {}).get("oid") == head]
    threads = pr["reviewThreads"]["nodes"]
    unresolved = [t for t in threads if not t["isResolved"]]

    def thread_review(t):
        c = t["comments"]["nodes"]
        return c[0]["pullRequestReview"]["databaseId"] if c and c[0].get("pullRequestReview") else None

    gates = []

    def gate(name, ok, detail):
        gates.append({"gate": name, "pass": ok, "detail": detail})

    gate("1 review on head", bool(on_head),
         "%d Copilot review(s) on head%s" % (len(on_head), ", efforts: " + ", ".join(sorted({effort(r) or "?" for r in on_head})) if on_head else "")
         if on_head else "no Copilot review on head %s; request one" % head[:12])

    gate("2 comments addressed", not unresolved,
         "all %d thread(s) resolved" % len(threads) if not unresolved else "%d unresolved thread(s)" % len(unresolved))

    if on_head:
        last = on_head[-1]
        findings = last["comments"]["totalCount"]
        open_on_last = [t for t in unresolved if thread_review(t) == last["databaseId"]]
        if findings == 0:
            gate("3 confirming review clean", True, "latest review on head has no findings")
        elif not open_on_last:
            gate("3 confirming review clean", False,
                 "latest review on head had %d finding(s), now resolved; request another review to confirm" % findings)
        else:
            gate("3 confirming review clean", False, "latest review on head has %d open finding(s)" % len(open_on_last))
    else:
        gate("3 confirming review clean", False, "needs a review on head first")

    nodes = pr["commits"]["nodes"]
    rollup = (nodes[0]["commit"].get("statusCheckRollup") or {}).get("state") if nodes else None
    problems = []
    if rollup != "SUCCESS":
        problems.append("checks: %s" % (rollup or "none ran; record manual validation"))
    if pr["isDraft"]:
        problems.append("draft")
    if pr["mergeable"] == "CONFLICTING":
        problems.append("conflicts")
    gate("4 CI green, mergeable", not problems, "checks green, out of draft, no conflicts" if not problems else "; ".join(problems))

    open_pr = pr["state"] == "OPEN"
    ready = open_pr and all(g["pass"] for g in gates)
    merge = "gh pr merge %d --merge --match-head-commit %s" % (pr["number"], head)
    gate("5 pinned merge", ready, merge if ready else ("PR is %s" % pr["state"].lower() if not open_pr else "blocked by the gates above"))
    return {"number": pr["number"], "title": pr["title"], "head": head, "ready": ready, "gates": gates}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report which merge gates a PR meets (read-only).")
    ap.add_argument("repo", help="owner/name")
    ap.add_argument("number", type=int)
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    a = ap.parse_args(argv)
    result = evaluate(fetch(a.repo, a.number))
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        print("#%d %s\nhead %s" % (result["number"], result["title"], result["head"]))
        for g in result["gates"]:
            print("  [%s] %-26s %s" % ("x" if g["pass"] else " ", g["gate"], g["detail"]))
        print("ready to merge" if result["ready"] else "not ready")
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
