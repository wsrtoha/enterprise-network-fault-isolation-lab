"""The frozen acceptance oracle: its exact bytes, every case through the real command, and proof that a miss fails."""
import hashlib
import json
import unittest

from support import ROOT, run_cli

ORACLE = ROOT / "tests" / "oracle" / "acceptance-oracle-v1.0.json"
SHA256 = "a9497f10c165a42c9ae17310a555e4b1a3fed5404f986caff53636d13c2cc528"


def matches(case, answer):
    return answer == (case["exit"], case["stdout"].encode("ascii"), case["stderr"].encode("ascii"))


class Oracle(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads(ORACLE.read_bytes())["cases"]

    def test_the_oracle_is_the_frozen_file(self):
        self.assertEqual(hashlib.sha256(ORACLE.read_bytes()).hexdigest(), SHA256)
        self.assertEqual([c["id"] for c in self.cases], ["T%03d" % n for n in range(1, 66)])

    def test_every_case_matches_exit_stdout_and_stderr(self):
        for case in self.cases:
            with self.subTest(case["id"]):
                answer = run_cli(bytes(case["stdin_bytes"]), case["argv"])
                self.assertTrue(matches(case, answer), answer)

    def test_a_wrong_exit_output_or_error_text_is_rejected(self):
        case = self.cases[0]
        code, out, err = good = run_cli(bytes(case["stdin_bytes"]), case["argv"])
        self.assertTrue(matches(case, good))
        for wrong in ((1, out, err), (code, out[:-1], err), (code, out + b"\n", err), (code, out[:-1] + b"\r\n", err),
                      (code, out.replace(b"P01", b"P02"), err), (code, out, b"\n")):
            self.assertFalse(matches(case, wrong), wrong)


if __name__ == "__main__":
    unittest.main()
