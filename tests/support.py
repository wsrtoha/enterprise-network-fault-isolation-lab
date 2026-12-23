"""Shared helpers: the module under test, small document builders and a runner for the real command."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISOLATE = ROOT / "isolate.py"
ORDER = ("LINK", "VLAN", "ROUTE", "DNS", "FIREWALL", "LOSS", "MTU", "SERVICE")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


isolate = load("isolate_under_test", ISOLATE)
INVALID = b'{"error":"INVALID"}\n'
USAGE = b'{"error":"USAGE"}\n'
IO_ERROR = b'{"error":"IO_ERROR"}\n'


def path(name="P01", **states):
    """One path on which every check passes, except the given ones."""
    return {"id": name, "checks": {**dict.fromkeys(ORDER, "PASS"), **states}}


def document(*paths):
    return {"version": 1, "paths": list(paths) or [path()]}


def encode(value):
    return json.dumps(value).encode("utf-8")


def result(**states):
    """The result for one path of a document that must be valid."""
    value = document(path(**states))
    isolate.validate(value)
    return isolate.analyze(value)["paths"][0]


def run_cli(data=b"", args=(), **options):
    proc = subprocess.run([sys.executable, "-B", str(ISOLATE), *args], input=data, capture_output=True, timeout=60,
                          **options)
    return proc.returncode, proc.stdout, proc.stderr
