"""S1: the byte limit, strict JSON, streams, and what one run may touch."""
import ast
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from support import INVALID, IO_ERROR, ISOLATE, USAGE, document, encode, isolate, path, run_cli

VALID = encode(document())
AUDITED = r"""
import os, runpy, sys
seen = []
def hook(event, args):
    if event.startswith(("socket.", "subprocess.", "shutil.", "winreg.", "ctypes.")) or event in (
            "os.system", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.spawn", "os.startfile", "os.putenv",
            "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.link", "os.symlink", "os.truncate", "os.chmod"):
        seen.append(event)
    elif event == "open":
        mode, flags = (list(args) + [None, None])[1:3]
        write = isinstance(mode, str) and any(c in mode for c in "wax+")
        if write or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)):
            seen.append("open for writing")
        elif not str(args[0]).endswith((".py", ".pyc")):
            seen.append("open " + str(args[0]))
sys.argv = [sys.argv[1]]
import json, re, select
sys.addaudithook(hook)
code = 0
try:
    PLANTED
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit as stop:
    code = stop.code
os.write(2, repr(seen).encode())
os._exit(code)
"""


def audited(data, cwd, planted="pass"):
    proc = subprocess.run([sys.executable, "-B", "-I", "-c", AUDITED.replace("PLANTED", planted), str(ISOLATE)],
                          input=data, capture_output=True, cwd=cwd, timeout=60)
    return proc.returncode, ast.literal_eval(proc.stderr.decode())


class Bytes(unittest.TestCase):
    def test_32768_bytes_are_accepted_and_32769_are_not(self):
        for size, expected in ((32768, 0), (32769, 2)):
            code, out, err = run_cli(VALID + b" " * (size - len(VALID)))
            self.assertEqual((code, err), (expected, b""), size)
            self.assertEqual(out == INVALID, expected == 2, size)

    def test_overflow_is_refused_while_the_sender_keeps_the_stream_open(self):
        proc = subprocess.Popen([sys.executable, "-B", str(ISOLATE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        try:
            proc.stdin.write(b" " * 32769)
            proc.stdin.flush()
            self.assertEqual(proc.wait(timeout=30), 2)
            self.assertEqual((proc.stdout.read(), proc.stderr.read()), (INVALID, b""))
        finally:
            proc.kill()
            proc.wait()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                stream.close()

    def test_no_read_asks_past_byte_32769(self):
        asked = []

        def read(fd, count):
            asked.append(count)
            return b" " * min(count, 20000)

        with mock.patch.object(isolate.os, "read", read):
            self.assertEqual(len(isolate.read_document()), 32769)
        self.assertEqual(asked, [32769, 12769])

    def test_a_late_byte_after_a_full_document_is_still_refused(self):
        full = VALID + b" " * (32768 - len(VALID))
        with mock.patch.object(isolate.os, "read", side_effect=[full, b"x"]):
            self.assertEqual(isolate.isolate(isolate.read_document()), (2, INVALID))

    def test_arguments_are_refused_before_standard_input_is_read(self):
        with mock.patch.object(isolate.os, "read", side_effect=AssertionError("read")), \
                mock.patch.object(isolate, "write_all") as written:
            for args in (["run"], ["--help"], [""], ["-"]):
                self.assertEqual(isolate.main(args), 2)
        self.assertEqual({call.args[0] for call in written.call_args_list}, {USAGE})


class Json(unittest.TestCase):
    def refused(self, raw):
        self.assertEqual(isolate.isolate(raw), (2, INVALID), raw[:80])

    def swap(self, old, new):
        self.assertIn(old, VALID)
        return VALID.replace(old, new, 1)

    def test_malformed_documents(self):
        for raw in (b"", b" ", b"{", VALID[:-1], VALID + b"x", VALID + b"\x00", VALID + VALID, b"null", b"[]", b"1",
                    b'"x"', b"{}", b"\xff", b"\xef\xbb\xbf" + VALID, VALID.decode().encode("utf-16"),
                    b"'version'", self.swap(b'"version"', b"version"), self.swap(b"}]", b"},]"),
                    self.swap(b", ", b",, "), b"/* c */" + VALID, b"\xc2\xa0" + VALID, b"\x0b" + VALID,
                    self.swap(b'"P01"', b'"P0\x011"'), self.swap(b'"P01"', b'"P\\q1"'), b"]" * 7, b'"\\'):
            self.refused(raw)

    def test_numbers_must_be_plain_integers(self):
        for token in (b"1.0", b"1e0", b"1E0", b"0.1e1", b"01", b"+1", b"1.", b".1", b"0x1", b"1_0", b"NaN", b"Infinity",
                      b"-Infinity", b"true", b"false", b"null", b'"1"', b"[1]", b"{}", b"-", b"1" * 30000,
                      "\u0661".encode(), "1\u0661".encode(), "\uff11".encode()):
            self.refused(self.swap(b'"version": 1', b'"version": ' + token))

    def test_non_ascii_text_is_refused_outside_strings_before_decoding(self):
        with self.assertRaises(isolate.Invalid):
            isolate._check_structure('{"a": \u0661}')
        isolate._check_structure('{"\u0661": "\u0661"}')

    def test_a_long_number_is_refused_whatever_the_interpreter_digit_limit(self):
        raw = self.swap(b'"version": 1', b'"version": ' + b"9" * 30000)
        for limit in ("0", "640"):
            self.assertEqual(run_cli(raw, env=dict(os.environ, PYTHONINTMAXSTRDIGITS=limit)), (2, INVALID, b""))

    def test_duplicate_keys_at_every_level(self):
        self.refused(b'{"version": 1, ' + VALID[1:])
        self.refused(self.swap(b'"id": "P01"', b'"id": "P01", "id": "P01"'))
        self.refused(self.swap(b'"DNS": "PASS"', b'"DNS": "PASS", "DNS": "PASS"'))

    def test_an_escaped_key_duplicates_its_plain_form_at_every_level(self):
        self.refused(self.swap(b'"version": 1', b'"version": 1, "versio\\u006e": 1'))
        self.refused(self.swap(b'"id": "P01"', b'"id": "P01", "\\u0069d": "P01"'))
        self.refused(self.swap(b'"DNS": "PASS"', b'"DNS": "PASS", "D\\u004eS": "PASS"'))

    def test_an_escaped_spelling_of_a_value_is_the_same_value(self):
        self.assertEqual(isolate.isolate(self.swap(b'"P01"', b'"\\u005001"')), isolate.isolate(VALID))

    def test_nesting_is_bounded_at_six_containers(self):
        self.assertEqual(isolate.parse(b"[" * 6 + b"]" * 6), [[[[[[]]]]]])
        for raw in (b"[" * 7 + b"]" * 7, b"[" * 32768, b'{"a":' * 7 + b"1" + b"}" * 7):
            with self.assertRaises(isolate.Invalid):
                isolate.parse(raw)
        self.assertEqual(isolate.parse(b'["[[[[[[[[[[", "\\"[[[[[[[[[["]'), ["[" * 10, '"' + "[" * 10])
        self.assertEqual(run_cli(b"[" * 32768), (2, INVALID, b""))

    def test_input_never_reaches_the_output(self):
        for raw in (encode(document(path(DNS="SENTINEL"))), b'{"SENTINEL": 1}', b"SENTINEL"):
            code, out, err = run_cli(raw)
            self.assertEqual((code, out, err), (2, INVALID, b""))


class Streams(unittest.TestCase):
    def test_arguments_are_refused_while_the_input_pipe_stays_open(self):
        proc = subprocess.Popen([sys.executable, "-B", str(ISOLATE), "x"], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.assertEqual(proc.wait(timeout=30), 2)
            self.assertEqual((proc.stdout.read(), proc.stderr.read()), (USAGE, b""))
        finally:
            proc.kill()
            proc.wait()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                stream.close()

    def test_short_reads_are_joined(self):
        with mock.patch.object(isolate.os, "read", side_effect=[VALID[n:n + 1] for n in range(len(VALID))] + [b""]):
            self.assertEqual(isolate.read_document(), VALID)

    def test_a_failure_after_partial_output_adds_nothing(self):
        for first, sent in ((OSError(), 0), (5, 5)):
            written = []

            def write(fd, data, outcomes=iter([first, OSError(), OSError()])):
                item = next(outcomes)
                if isinstance(item, Exception):
                    raise item
                written.append(bytes(data[:item]))
                return item

            with mock.patch.object(isolate.os, "write", write), \
                    mock.patch.object(isolate, "read_document", return_value=VALID):
                self.assertEqual(isolate.main([]), 3)
            self.assertEqual(len(b"".join(written)), sent)

    def test_a_failed_read_is_an_io_error(self):
        with mock.patch.object(isolate.os, "read", side_effect=OSError), mock.patch.object(isolate, "write_all") as written:
            self.assertEqual(isolate.main([]), 3)
        written.assert_called_once_with(IO_ERROR)

    def test_a_write_only_standard_input_is_an_io_error(self):
        with open(os.devnull, "wb") as handle:
            proc = subprocess.run([sys.executable, "-B", str(ISOLATE)], stdin=handle, capture_output=True, timeout=60)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (3, IO_ERROR, b""))

    def test_closed_descriptors(self):
        if os.name == "nt":
            self.skipTest("closing a descriptor in the child needs a POSIX fork")
        for closed, expected in ((0, (3, IO_ERROR, b"")), (1, (3, b"", b"")), (2, (0, isolate.isolate(VALID)[1], b""))):
            proc = subprocess.run([sys.executable, "-B", str(ISOLATE)], input=VALID, capture_output=True, timeout=60,
                                  preexec_fn=lambda number=closed: os.close(number))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), expected, closed)

    def test_ctrl_c_while_modules_load_exits_130(self):
        starter = ("import builtins, runpy, sys\nreal = builtins.__import__\n"
                   "def load(name, *args, **kwargs):\n    if name == 'select':\n        raise KeyboardInterrupt\n"
                   "    return real(name, *args, **kwargs)\nbuiltins.__import__ = load\n"
                   "runpy.run_path(sys.argv[1], run_name='__main__')")
        proc = subprocess.run([sys.executable, "-B", "-c", starter, str(ISOLATE)], input=VALID, capture_output=True,
                              timeout=60)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (130, b"", b""))

    def test_a_closed_reader_exits_3_without_a_traceback(self):
        for args in ([], ["extra"]):
            read_end, write_end = os.pipe()
            os.close(read_end)
            try:
                proc = subprocess.run([sys.executable, "-B", str(ISOLATE), *args], input=VALID, stdout=write_end,
                                      stderr=subprocess.PIPE, timeout=60)
            finally:
                os.close(write_end)
            self.assertEqual((proc.returncode, proc.stderr), (3, b""))

    def test_a_full_device_exits_3(self):
        if not os.path.exists("/dev/full"):
            self.skipTest("no /dev/full on this platform")
        with open("/dev/full", "wb", buffering=0) as full:
            proc = subprocess.run([sys.executable, "-B", str(ISOLATE)], input=VALID, stdout=full, stderr=subprocess.PIPE,
                                  timeout=60)
        self.assertEqual((proc.returncode, proc.stderr), (3, b""))

    def test_short_writes_continue_and_a_stalled_write_fails(self):
        sent = []

        def write(fd, data):
            sent.append(bytes(data[:3]))
            return len(sent[-1])

        with mock.patch.object(isolate.os, "write", write):
            isolate.write_all(b"abcdefgh")
        self.assertEqual(b"".join(sent), b"abcdefgh")
        with mock.patch.object(isolate.os, "write", return_value=0), self.assertRaises(OSError):
            isolate.write_all(b"x")

    def test_non_blocking_streams_wait(self):
        waits = []
        with mock.patch.object(isolate.select, "select", lambda *a: waits.append(a)):
            with mock.patch.object(isolate.os, "read", side_effect=[BlockingIOError(), b"ab", b""]):
                self.assertEqual(isolate.read_document(), b"ab")
            with mock.patch.object(isolate.os, "write", side_effect=[BlockingIOError(), 2]):
                isolate.write_all(b"ab")
        self.assertEqual(waits, [([0], [], []), ([], [1], [])])

    def test_interrupt_during_a_read_exits_130_with_no_output(self):
        if os.name == "nt":
            self.skipTest("SIGINT delivery to a child differs on Windows")
        # A background shell can start this suite with SIGINT ignored, and children inherit that.
        proc = subprocess.Popen([sys.executable, "-B", str(ISOLATE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        try:
            proc.stdin.write(VALID[:20])
            proc.stdin.flush()
            time.sleep(1.0)
            proc.send_signal(signal.SIGINT)
            out, err = proc.communicate(timeout=30)
        finally:
            proc.kill()
            proc.wait()
        self.assertEqual((proc.returncode, out, err), (130, b"", b""))


class Effects(unittest.TestCase):
    def test_a_run_opens_no_file_starts_nothing_and_leaves_nothing(self):
        for data, expected in ((VALID, 0), (encode(document(path(DNS="FAIL"))), 1), (b"{", 2)):
            with tempfile.TemporaryDirectory() as empty:
                self.assertEqual(audited(data, empty), (expected, []))
                self.assertEqual(os.listdir(empty), [])

    def test_the_audit_hook_reports_planted_effects(self):
        planted = "open('x.txt', 'w').close(); open(os.devnull).close(); import socket; socket.socket().close()"
        with tempfile.TemporaryDirectory() as empty:
            _, seen = audited(VALID, empty, planted)
        self.assertIn("open for writing", seen)
        self.assertIn("open " + os.devnull, seen)
        self.assertIn("socket.__new__", seen)

    def test_the_source_imports_only_five_modules_and_reads_no_clock_or_environment(self):
        tree = ast.parse(ISOLATE.read_text(encoding="utf-8"))
        imports = {n.name for node in ast.walk(tree) if isinstance(node, ast.Import) for n in node.names}
        self.assertEqual(imports, {"json", "os", "re", "select", "sys"})
        self.assertFalse([node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)])
        used = {node.attr for node in ast.walk(tree)
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os"}
        self.assertEqual(used, {"read", "write"})
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        self.assertFalse(names & {"open", "exec", "eval", "compile", "__import__", "print", "input"})

    def test_output_is_one_sorted_compact_ascii_line(self):
        _, out, _ = run_cli(VALID)
        self.assertEqual(out, json.dumps(json.loads(out), sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n")


if __name__ == "__main__":
    unittest.main()
