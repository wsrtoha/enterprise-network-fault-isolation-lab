# Demonstration guide

## Run it

From the repository root:

```
python3 -B demo/run_demo.py
python3 -B demo/run_demo.py --output demo-results
```

The second form also writes `results.json` and `summary.md` into a new directory. That path must not exist, contain `..` or pass through a symbolic link. Compare the files with the committed copies:

```
diff -u demo/results/results.json demo-results/results.json
diff -u demo/results/summary.md demo-results/summary.md
```

## Scenarios

| Scenario | What it shows | Exit |
|---|---|---|
| clear | eight passed checks | 0 |
| vlan-cascade | one candidate with six symptoms below it | 1 |
| routing | a pass in the middle that does not clear an earlier failure | 1 |
| firewall | a failure on one branch while DNS passes on the other | 1 |
| dns-and-mtu | two candidates on one path | 1 |
| loss | one failed check with no effect below it | 1 |
| stale | an old result that leaves a failure unresolved | 1 |
| conflict | a clear candidate next to contradictory results | 1 |
| several-paths | three paths, given out of order, with three decisions | 1 |
| bad-state | one unknown state, so no path gets a result | 2 |
| malformed | text that stops in the middle | 2 |

Inputs, explanations and expected answers are literal values in `demo/scenarios.json`. The runner never works out an expected answer.

## Read the result

PASS means that the exit code, the output bytes and the empty standard error all matched. Exit 1 or 2 from a scenario can therefore be a PASS. The runner itself exits 0 when every scenario passes and 1 when any fails.

If a write fails, or you press Ctrl-C while it writes, the runner removes the files it created. It leaves the directory in place when something else has written there. When several runs use the same new directory, the first to create it wins and the others exit 2.
