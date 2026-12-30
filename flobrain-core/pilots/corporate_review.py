"""Read-only corporate review pilot. Run with --test or pipe a JSON array on stdin.

Each row needs a unique opaque id, one or more roles and ISO review date (due).
Supply pseudonymous owner and buddy ids and explicit true flags only for
documented evidence. Outputs are prompts for human review, never approvals.
No source documents, credentials, names or account details are needed.
"""
import json
import sys
import unittest
from datetime import date

CHECKS = {
    "administration": ("procedure",),
    "legal": ("source_checked", "reviewer_confirmed"),
    "finance": ("mailbox_verified", "renewal_verified"),
    "compliance": ("evidence_checked",),
    "secretary": ("entity_verified", "authority_checked"),
    "access": ("recovery_tested",),
}


def review(rows, today):
    results = {}
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty snapshot")
    for row in rows:
        key = row["id"]
        roles = row["roles"]
        if not isinstance(key, str) or not key.strip() or key in results:
            raise ValueError("Missing or repeated identifier")
        if not isinstance(roles, list) or not roles or not set(roles) <= CHECKS.keys():
            raise ValueError("Invalid roles")
        flags = set()
        for field in ("owner", "buddy"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                flags.add(field)
        if not flags and row["owner"].strip() == row["buddy"].strip():
            flags.add("distinct_buddy")
        for role in roles:
            for check in CHECKS[role]:
                if row.get(check) is not True:
                    flags.add("unconfirmed_" + check)
        for field in ("due", "notice", "renewal"):
            if field != "due" and field not in row:
                continue
            try:
                days = (date.fromisoformat(row[field]) - today).days
            except (KeyError, TypeError, ValueError):
                flags.add(field + "_unknown")
                continue
            if days < 0:
                flags.add(field + "_past_review")
            elif days <= 30:
                flags.add(field + ("_within_7" if days <= 7 else "_within_30"))
        results[key] = sorted(flags)
    return results


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="r", owner="a", buddy="b", roles=["administration"],
                        procedure=True, due="2027-03-01")

    def check(self, **changes):
        return review([dict(self.row, **changes)], date(2026, 12, 29))["r"]

    def test_clean(self):
        self.assertEqual(self.check(), [])

    def test_date_boundaries(self):
        for day, expected in [("2026-12-28", "past_review"), ("2026-12-29", "within_7"),
                              ("2027-01-05", "within_7"), ("2027-01-28", "within_30"),
                              ("invalid", "unknown"), (None, "unknown")]:
            self.assertEqual(self.check(due=day), ["due_" + expected])

    def test_notice_before_renewal(self):
        self.assertEqual(self.check(notice="2027-01-01", renewal="2027-02-01"),
                         ["notice_within_7"])

    def test_separation(self):
        self.assertEqual(self.check(buddy=" a "), ["distinct_buddy"])
        self.assertEqual(self.check(owner="", buddy=None), ["buddy", "owner"])

    def test_all_roles(self):
        self.assertEqual(self.check(roles=list(CHECKS), procedure="true"),
                         sorted("unconfirmed_" + c for checks in CHECKS.values() for c in checks))

    def test_reject_incomplete_snapshot(self):
        for rows in [[], [self.row, self.row], [dict(self.row, roles=["unknown"])]]:
            with self.assertRaises(ValueError):
                review(rows, date.today())

    def test_replay_and_privacy(self):
        self.assertEqual(self.check(extra="sensitive"), self.check())


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        snapshot = json.load(sys.stdin)
        print(json.dumps(review(snapshot, date.fromisoformat(sys.argv[1])), sort_keys=True))
