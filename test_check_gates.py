import unittest

from check_gates import evaluate

HEAD = "a" * 40
OLD = "b" * 40


def review(oid=HEAD, findings=0, rid=1, login="copilot-pull-request-reviewer[bot]", effort="Lite"):
    return {"author": {"login": login}, "commit": {"oid": oid}, "state": "COMMENTED",
            "body": "summary\n<sub>Review effort: %s</sub>" % effort, "databaseId": rid,
            "comments": {"totalCount": findings}}


def thread(resolved, rid=1):
    return {"isResolved": resolved, "comments": {"nodes": [{"pullRequestReview": {"databaseId": rid}}]}}


def pr(reviews=(), threads=(), rollup="SUCCESS", draft=False, mergeable="MERGEABLE", state="OPEN"):
    return {"number": 7, "title": "t", "state": state, "isDraft": draft, "mergeable": mergeable,
            "headRefOid": HEAD, "reviews": {"nodes": list(reviews)}, "reviewThreads": {"nodes": list(threads)},
            "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": rollup} if rollup else None}}]}}


def gates(p):
    return {g["gate"][0]: g for g in evaluate(p)["gates"]}


class Gates(unittest.TestCase):
    def test_clean_pr_is_ready_with_pinned_command(self):
        r = evaluate(pr([review(findings=0)]))
        self.assertTrue(r["ready"])
        self.assertIn("--match-head-commit " + HEAD, r["gates"][-1]["detail"])

    def test_review_on_old_head_does_not_count(self):
        g = gates(pr([review(oid=OLD)]))
        self.assertFalse(g["1"]["pass"])
        self.assertFalse(g["3"]["pass"])

    def test_non_copilot_review_ignored(self):
        self.assertFalse(gates(pr([review(login="someone")]))["1"]["pass"])

    def test_unresolved_thread_fails_gate_2(self):
        g = gates(pr([review(findings=0, rid=2)], [thread(False, rid=1)]))
        self.assertFalse(g["2"]["pass"])
        self.assertTrue(g["3"]["pass"])

    def test_findings_resolved_still_need_confirming_round(self):
        g = gates(pr([review(findings=2)], [thread(True), thread(True)]))
        self.assertTrue(g["2"]["pass"])
        self.assertFalse(g["3"]["pass"])
        self.assertIn("request another review", g["3"]["detail"])

    def test_open_findings_on_latest_review(self):
        g = gates(pr([review(findings=1)], [thread(False)]))
        self.assertIn("1 open finding", g["3"]["detail"])

    def test_latest_review_on_head_decides(self):
        r = evaluate(pr([review(findings=1, rid=1), review(findings=0, rid=2)], [thread(True, rid=1)]))
        self.assertTrue(r["ready"])

    def test_no_checks_ran_is_not_green(self):
        g = gates(pr([review()], rollup=None))
        self.assertFalse(g["4"]["pass"])
        self.assertIn("record manual validation", g["4"]["detail"])

    def test_draft_and_conflicts_block(self):
        g = gates(pr([review()], draft=True, mergeable="CONFLICTING"))
        self.assertEqual(g["4"]["detail"], "draft; conflicts")

    def test_failing_checks_block(self):
        self.assertFalse(evaluate(pr([review()], rollup="FAILURE"))["ready"])

    def test_merged_pr_is_not_ready(self):
        r = evaluate(pr([review()], state="MERGED"))
        self.assertFalse(r["ready"])
        self.assertEqual(r["gates"][-1]["detail"], "PR is merged")


if __name__ == "__main__":
    unittest.main()
