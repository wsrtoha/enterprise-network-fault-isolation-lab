"""S3: every failure pattern and every gap position against a hand-written table, then named cases and ordering."""
import copy
import itertools
import json
import random
import unittest

from support import ORDER, document, encode, isolate, path, result, run_cli

# Written out by hand for the tests. The product derives the same sets from its direct dependencies.
ABOVE = {
    "LINK": "",
    "VLAN": "LINK",
    "ROUTE": "LINK VLAN",
    "DNS": "LINK VLAN ROUTE",
    "FIREWALL": "LINK VLAN ROUTE",
    "LOSS": "LINK VLAN ROUTE FIREWALL",
    "MTU": "LINK VLAN ROUTE FIREWALL",
    "SERVICE": "LINK VLAN ROUTE DNS FIREWALL LOSS MTU",
}
GAPS = ("UNKNOWN", "STALE", "CONFLICT")


def expected(states):
    """The rules written again as set arithmetic over the table above."""
    failed = {c for c in ORDER if states[c] == "FAIL"}
    gaps = {c for c in ORDER if states[c] in GAPS}
    symptoms = {c for c in failed if failed & set(ABOVE[c].split())}
    unresolved = {c for c in failed - symptoms if gaps & set(ABOVE[c].split())}
    causes = failed - symptoms - unresolved
    ordered = lambda names: [c for c in ORDER if c in names]  # noqa: E731
    return {"id": "P01", "candidates": ordered(causes), "symptoms": ordered(symptoms),
            "unresolved": ordered(unresolved), "gaps": [{"check": c, "state": states[c]} for c in ordered(gaps)],
            "decision": "ISOLATE" if causes else "REVIEW" if gaps else "CLEAR"}


class Exhaustive(unittest.TestCase):
    def test_all_256_failure_patterns(self):
        seen = set()
        for pattern in itertools.product(("PASS", "FAIL"), repeat=8):
            states = dict(zip(ORDER, pattern))
            answer = result(**states)
            self.assertEqual(answer, expected(states))
            self.assertEqual((answer["unresolved"], answer["gaps"]), ([], []))
            self.assertEqual(answer["decision"] == "CLEAR", "FAIL" not in pattern)
            seen.add(json.dumps(answer))
        self.assertEqual(len(seen), 256)

    def test_every_pattern_of_pass_fail_and_gap_for_each_gap_state(self):
        for gap in GAPS:
            for pattern in itertools.product(("PASS", "FAIL", gap), repeat=8):
                states = dict(zip(ORDER, pattern))
                self.assertEqual(isolate.analyze_path(path(**states)), expected(states))

    def test_the_derived_ancestors_equal_the_table(self):
        self.assertEqual({k: set(v) for k, v in isolate.ANCESTORS.items()}, {k: set(v.split()) for k, v in ABOVE.items()})
        self.assertEqual(tuple(isolate.DEPENDS), ORDER)


class Rules(unittest.TestCase):
    def lists(self, **states):
        answer = result(**states)
        return answer["candidates"], answer["symptoms"], answer["unresolved"], answer["decision"]

    def test_a_pass_between_two_failures_clears_nothing(self):
        self.assertEqual(self.lists(LINK="FAIL", SERVICE="FAIL"), (["LINK"], ["SERVICE"], [], "ISOLATE"))

    def test_a_gap_behind_a_pass_still_leaves_a_failure_unresolved(self):
        self.assertEqual(self.lists(LINK="STALE", MTU="FAIL"), ([], [], ["MTU"], "REVIEW"))

    def test_a_failed_ancestor_takes_precedence_over_a_gap(self):
        self.assertEqual(self.lists(ROUTE="FAIL", DNS="UNKNOWN", SERVICE="FAIL"), (["ROUTE"], ["SERVICE"], [], "ISOLATE"))
        self.assertEqual(self.lists(LINK="UNKNOWN", ROUTE="FAIL", SERVICE="FAIL"), ([], ["SERVICE"], ["ROUTE"], "REVIEW"))

    def test_siblings_do_not_affect_each_other(self):
        for one, two in (("DNS", "FIREWALL"), ("DNS", "LOSS"), ("DNS", "MTU"), ("LOSS", "MTU")):
            self.assertEqual(self.lists(**{one: "FAIL", two: "FAIL"}), ([one, two], [], [], "ISOLATE"))
            for gap in GAPS:
                self.assertEqual(self.lists(**{one: "FAIL", two: gap}), ([one], [], [], "ISOLATE"))
                self.assertEqual(self.lists(**{one: gap, two: "FAIL"}), ([two], [], [], "ISOLATE"))

    def test_a_gap_below_a_failure_does_not_weaken_it(self):
        answer = result(VLAN="FAIL", SERVICE="CONFLICT")
        self.assertEqual((answer["candidates"], answer["gaps"]), (["VLAN"], [{"check": "SERVICE", "state": "CONFLICT"}]))

    def test_a_gap_alone_needs_a_review(self):
        for check in ORDER:
            for gap in GAPS:
                self.assertEqual(self.lists(**{check: gap}), ([], [], [], "REVIEW"))


class Documents(unittest.TestCase):
    def sample(self, seed):
        pick = random.Random(seed)
        names = pick.sample(["P%02d" % n for n in range(1, 100)], pick.randint(2, 16))
        return document(*(path(n, **{c: pick.choice(("PASS", "PASS", "FAIL") + GAPS) for c in ORDER}) for n in names))

    def test_paths_are_judged_alone_and_sorted(self):
        for seed in range(50):
            value = self.sample(seed)
            alone = [isolate.analyze(document(p))["paths"][0] for p in value["paths"]]
            self.assertEqual(isolate.analyze(value)["paths"], sorted(alone, key=lambda p: p["id"]))

    def test_order_of_paths_and_keys_does_not_matter_and_the_input_is_unchanged(self):
        for seed in range(20):
            value, pick = self.sample(seed), random.Random(seed)
            answer = isolate.isolate(encode(value))
            shuffled = copy.deepcopy(value)
            pick.shuffle(shuffled["paths"])
            for item in shuffled["paths"]:
                item["checks"] = dict(pick.sample(sorted(item["checks"].items()), 8))
            before = copy.deepcopy(shuffled)
            isolate.analyze(shuffled)
            self.assertEqual(shuffled, before)
            self.assertEqual(isolate.isolate(encode(shuffled)), answer)

    def test_exit_0_needs_every_path_clear(self):
        self.assertEqual(run_cli(encode(document(path("P01"), path("P02"))))[0], 0)
        for state in ("FAIL",) + GAPS:
            self.assertEqual(run_cli(encode(document(path("P01"), path("P02", SERVICE=state))))[0], 1)


if __name__ == "__main__":
    unittest.main()
