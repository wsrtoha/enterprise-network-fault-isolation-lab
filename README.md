# Network fault isolation lab

Three checks fail on one network path: DNS, MTU and the service itself. The service failure is a symptom. DNS and MTU sit on separate branches, so there are two places to look, and fixing one may leave the service down. This offline Python lab sorts failed checks into likely starting points, symptoms and cases with too little evidence.

Version 0.1.0. The network and every result are invented. The tool reads one JSON document and prints one line. It opens no socket, sends no probe and changes no device.

## Quick start

Python 3.11 to 3.13, no packages to install. From the repository root in a POSIX shell or `cmd`:

```
python3 -B isolate.py < examples/dns-and-mtu.json
```

Output, exit code 1:

```
{"paths":[{"candidates":["DNS","MTU"],"decision":"ISOLATE","gaps":[],"id":"P01","symptoms":["SERVICE"],"unresolved":[]}]}
```

Exit code 1 is a normal answer. It means at least one path needs a person to look at it. `examples/clear.json` gives exit 0, and `examples/several-paths.json` shows three paths with three different decisions.

## Worked case: two candidates on one path

In `examples/dns-and-mtu.json`, LINK, VLAN, ROUTE, FIREWALL and LOSS pass. DNS, MTU and SERVICE fail.

1. DNS depends on ROUTE, VLAN and LINK. All three pass, so DNS is a candidate.
2. MTU depends on FIREWALL, ROUTE, VLAN and LINK. All four pass, so MTU is a second candidate.
3. SERVICE depends on DNS and MTU, among others. Both failed, so SERVICE is a symptom.

If the DNS result were STALE instead of FAIL, MTU would still be a candidate and SERVICE would still be a symptom. DNS would move to the gaps, because an old result says nothing either way.

## Dependencies

An arrow points from a check to the checks that need it. This design belongs to the lab and describes no real network. VLAN is the network segment, DNS the name lookup, MTU the largest packet that gets through, and LOSS a test for dropped packets.

```mermaid
flowchart LR
    LINK --> VLAN --> ROUTE
    ROUTE --> DNS --> SERVICE
    ROUTE --> FIREWALL
    FIREWALL --> LOSS --> SERVICE
    FIREWALL --> MTU --> SERVICE
```

## How a failure is classified

Every check above the failed one counts, even when a check between them passes. The first line that applies wins.

| Result | When |
|---|---|
| symptom | any check above it failed |
| unresolved | no check above it failed, but at least one has a gap |
| candidate | every check above it passed |

A gap is a check whose state is UNKNOWN, STALE or CONFLICT. The report lists each one with its state. DNS and FIREWALL never affect each other, and neither do LOSS and MTU.

Each path then gets one decision:

| Decision | When |
|---|---|
| ISOLATE | at least one candidate |
| REVIEW | no candidate, but at least one gap |
| CLEAR | every check passed |

The rules rest on three assumptions: the dependencies are right, each state is reported correctly, and the paths are independent. A candidate is where to look first, not a proven cause. [docs/diagnosis-policy.md](docs/diagnosis-policy.md) gives the reasons behind these rules.

## Input

One JSON object of at most 32768 bytes, with exactly these fields.

| Field | Value |
|---|---|
| `version` | 1 |
| `paths` | 1 to 16 paths |
| path `id` | `P01` to `P99`, unique |
| path `checks` | all eight checks: `LINK`, `VLAN`, `ROUTE`, `DNS`, `FIREWALL`, `LOSS`, `MTU`, `SERVICE` |
| each check | `PASS`, `FAIL`, `UNKNOWN`, `STALE` or `CONFLICT` |

The person who prepares the document decides which state applies. The tool does not calculate STALE from a date or CONFLICT from two results. A duplicate key, an extra field or one unknown state rejects the whole document, and the message never repeats the input.

## Exit codes

| Exit | Output |
|---|---|
| 0 | the report, with every path CLEAR |
| 1 | the report, with any other decision |
| 2 | `{"error":"INVALID"}`, or `{"error":"USAGE"}` if any argument was given |
| 3 | `{"error":"IO_ERROR"}` if standard input failed. If standard output failed, do not rely on any output |
| 130 | interrupted by Ctrl-C. Do not rely on any output |

## Demonstration

```
python3 -B demo/run_demo.py
```

Eleven scenarios run through the real command and are compared with literal expected answers. The committed output is in [demo/results/summary.md](demo/results/summary.md), and [docs/demo-guide.md](docs/demo-guide.md) explains how to reproduce it.

## Testing

```
python3 -B -W always::ResourceWarning -m unittest discover -s tests
python3 tests/privacy_scan.py
```

The suite runs 65 frozen acceptance cases through the command. It also compares the rules with a table written by hand, for all 256 patterns of passed and failed checks. The same table covers every pattern that adds one kind of gap. [docs/requirements-to-tests.md](docs/requirements-to-tests.md) maps each requirement to its tests. Run `python3 tests/privacy_scan.py --self-test` on Linux, because it checks Unix permissions and named pipes. The credential gate needs `detect-secrets` 1.5.0: `python3 tests/credential_gate.py`, then the same with `--unfiltered`.

## Provenance

This is personal work with invented data. The implementation is AI-assisted: an AI model wrote the code, tests and documents from a written specification, and the author directed the work. No real topology, address, device export or vendor logic was used. [docs/review-history.md](docs/review-history.md) records what was checked, and [docs/known-limitations.md](docs/known-limitations.md) lists what the tool cannot tell you.

## License

Apache License 2.0. See `LICENSE`.
