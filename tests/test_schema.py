"""S2: exact fields, ids, states, limits, and refusal of the whole document."""
import copy
import unittest

from support import INVALID, ORDER, document, encode, isolate, path, run_cli

WRONG = [None, True, False, 0, 1.5, "", "x", [], {}, ["PASS"], {"PASS": 1}]


class Schema(unittest.TestCase):
    def bad(self, value, note=None):
        with self.assertRaises(isolate.Invalid, msg=note):
            isolate.validate(value)

    def test_every_state_is_accepted_for_every_check(self):
        for check in ORDER:
            for state in ("PASS", "FAIL", "UNKNOWN", "STALE", "CONFLICT"):
                isolate.validate(document(path(**{check: state})))

    def test_other_states_are_refused_for_every_check(self):
        near = ["pass", "Pass", "PASS ", " PASS", "PASS\n", "PASS\u0000", "\u0420ASS", "PAS\u017f", "\uff30ASS", "OK", "FAILED",
                "UNKNOWN,STALE"]
        for check in ORDER:
            for value in near + WRONG:
                self.bad(document(path(**{check: value})), (check, value))

    def test_ids(self):
        for value in ("P01", "P09", "P10", "P99"):
            isolate.validate(document(path(value)))
        for value in ["P00", "P1", "P001", "P100", "p01", "Q01", "P01 ", " P01", "P01\n", "\nP01", "P-1", "P+1", "P0x",
                      "P0\u0661", "P\uff10\uff11", "\u042001", 1, *WRONG]:
            self.bad(document(path(value)), repr(value))

    def test_duplicate_ids(self):
        isolate.validate(document(path("P01"), path("P02")))
        self.bad(document(path("P01"), path("P02"), path("P01", DNS="FAIL")))

    def test_one_to_sixteen_paths(self):
        many = [path("P%02d" % n) for n in range(1, 18)]
        isolate.validate(document(*many[:1]))
        isolate.validate(document(*many[:16]))
        self.bad(document(*many))
        self.bad({"version": 1, "paths": []})

    def test_the_version_is_the_integer_one(self):
        for value in WRONG + [2, -1, 1.0, "1", 10 ** 400]:
            self.bad(dict(document(), version=value), repr(value)[:20])

    def test_containers_have_the_right_type(self):
        for value in WRONG:
            self.bad(value)
            self.bad(dict(document(), paths=value))
            self.bad(document(value))
            self.bad(document({"id": "P01", "checks": value}))

    def test_missing_extra_and_misspelled_fields_at_every_level(self):
        places = (lambda d: d, lambda d: d["paths"][0], lambda d: d["paths"][0]["checks"])
        for place in places:
            for field in list(place(document())):
                value = copy.deepcopy(document())
                kept = place(value).pop(field)
                self.bad(value, field)
                place(value)[field.swapcase()] = kept
                self.bad(value, field)
            value = copy.deepcopy(document())
            place(value)["note"] = "PASS"
            self.bad(value)

    def test_one_bad_path_rejects_every_path(self):
        value = document(path("P01", LINK="FAIL"), path("P02", DNS="MAYBE"), path("P03"))
        self.assertEqual(run_cli(encode(value)), (2, INVALID, b""))


if __name__ == "__main__":
    unittest.main()
