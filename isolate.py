"""Offline fault isolation for an invented network test chain.

Usage: python3 -B isolate.py < batch.json

One run reads one JSON document from standard input and writes one line of JSON to standard output. parse,
validate and analyze are pure functions: they take values, return new values and touch no file, network, clock or
environment. Only the functions below the "command" line read or write a stream.

Exit: 0 every path is CLEAR, 1 any other valid result, 2 bad arguments or an invalid document, 3 a failed stream,
130 interrupted.
"""
import sys

try:
    import json
    import os
    import re
    import select
except KeyboardInterrupt:
    # Loading these takes most of the time before main() can handle Ctrl-C.
    sys.exit(130)

VERSION = "0.1.0"
MAX_BYTES = 32768
MAX_DEPTH = 6
MAX_PATHS = 16

# Each check with the checks it depends on directly, in topological order. The design is fictional.
DEPENDS = {
    "LINK": (),
    "VLAN": ("LINK",),
    "ROUTE": ("VLAN",),
    "DNS": ("ROUTE",),
    "FIREWALL": ("ROUTE",),
    "LOSS": ("FIREWALL",),
    "MTU": ("FIREWALL",),
    "SERVICE": ("DNS", "LOSS", "MTU"),
}
GAPS = ("UNKNOWN", "STALE", "CONFLICT")
STATES = ("PASS", "FAIL") + GAPS
PATH_ID = re.compile(r"P(?!00)[0-9]{2}")


def _ancestors():
    # DEPENDS is in topological order, so the ancestors of every parent are already known.
    known = {}
    for check, parents in DEPENDS.items():
        known[check] = frozenset(parents).union(*(known[p] for p in parents))
    return known


ANCESTORS = _ancestors()


class Invalid(ValueError):
    """The document is refused as a whole."""


# ---------------------------------------------------------------- strict JSON

def _check_structure(text):
    """Bound the nesting before the decoder recurses, and refuse any non-ASCII character outside a string."""
    depth, in_string, escaped = 0, False, False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise Invalid("nesting")
        elif char in "]}":
            depth -= 1
        elif char > "\x7f":
            raise Invalid("token")


def _object(pairs):
    # Keys arrive decoded, so an escaped spelling of a key counts as the same key.
    value = dict(pairs)
    if len(value) != len(pairs):
        raise Invalid("duplicate key")
    return value


def _refuse(token):
    raise Invalid("number")


def parse(raw):
    """Decode one strict JSON document from bytes. Raise Invalid for anything else."""
    if len(raw) > MAX_BYTES:
        raise Invalid("size")
    try:
        text = raw.decode("utf-8")
        _check_structure(text)
        return json.loads(text, object_pairs_hook=_object, parse_float=_refuse, parse_constant=_refuse)
    except Invalid:
        raise
    except ValueError:
        raise Invalid("json") from None


# ---------------------------------------------------------------- schema

def _fields(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise Invalid("fields")


def validate(document):
    """Raise Invalid unless the decoded document matches the schema exactly."""
    _fields(document, ("version", "paths"))
    # bool is a subclass of int, so the exact type is compared.
    if type(document["version"]) is not int or document["version"] != 1:
        raise Invalid("version")
    if type(document["paths"]) is not list or not 1 <= len(document["paths"]) <= MAX_PATHS:
        raise Invalid("paths")
    seen = set()
    for path in document["paths"]:
        _fields(path, ("id", "checks"))
        name = path["id"]
        if type(name) is not str or not PATH_ID.fullmatch(name) or name in seen:
            raise Invalid("id")
        seen.add(name)
        _fields(path["checks"], DEPENDS)
        for state in path["checks"].values():
            if type(state) is not str or state not in STATES:
                raise Invalid("state")


# ---------------------------------------------------------------- analysis

def classify(check, checks):
    """Say what one failed check is. Every ancestor counts, including those behind a PASS."""
    above = {checks[name] for name in ANCESTORS[check]}
    if "FAIL" in above:
        return "symptoms"
    if above.intersection(GAPS):
        return "unresolved"
    return "candidates"


def analyze_path(path):
    """Return the result for one path. Nothing is inferred from other paths."""
    checks = path["checks"]
    result = {"id": path["id"], "candidates": [], "symptoms": [], "unresolved": [], "gaps": []}
    for check in DEPENDS:
        if checks[check] == "FAIL":
            result[classify(check, checks)].append(check)
        elif checks[check] in GAPS:
            result["gaps"].append({"check": check, "state": checks[check]})
    if result["candidates"]:
        result["decision"] = "ISOLATE"
    elif result["gaps"]:
        # An unresolved failure always has a gap above it, so this covers both.
        result["decision"] = "REVIEW"
    else:
        result["decision"] = "CLEAR"
    return result


def analyze(document):
    """Return the report for a validated document. The document is not changed."""
    return {"paths": [analyze_path(path) for path in sorted(document["paths"], key=lambda item: item["id"])]}


def render(value):
    """One line of ASCII JSON with sorted keys and no spaces."""
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def isolate(raw):
    """Return (exit code, output bytes) for the bytes of one document."""
    try:
        document = parse(raw)
        validate(document)
    except Invalid:
        return 2, render({"error": "INVALID"})
    report = analyze(document)
    return int(any(path["decision"] != "CLEAR" for path in report["paths"])), render(report)


# ---------------------------------------------------------------- command

def read_document():
    """Read to end of file, or stop at the first byte over the limit without waiting for the rest."""
    data = b""
    while len(data) <= MAX_BYTES:
        try:
            chunk = os.read(0, MAX_BYTES + 1 - len(data))
        except BlockingIOError:
            select.select([0], [], [])
            continue
        if not chunk:
            break
        data += chunk
    return data


def write_all(data):
    """Write every byte to standard output, waiting when a non-blocking stream is full."""
    while data:
        try:
            sent = os.write(1, data)
        except BlockingIOError:
            select.select([], [1], [])
            continue
        if sent <= 0:
            raise OSError("no progress")
        data = data[sent:]


def main(args):
    try:
        try:
            code, output = (2, render({"error": "USAGE"})) if args else isolate(read_document())
        except OSError:
            code, output = 3, render({"error": "IO_ERROR"})
        try:
            write_all(output)
        except OSError:
            # Standard output itself failed. A second message could only land after a partial first one.
            return 3
        return code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
