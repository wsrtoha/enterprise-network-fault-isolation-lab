# Diagnosis policy

The eight checks and their dependencies are invented for this lab. LOSS and MTU arrive as finished results, so the tool applies no thresholds.

| Check | Depends directly on | Everything above it |
|---|---|---|
| LINK | none | none |
| VLAN | LINK | LINK |
| ROUTE | VLAN | LINK, VLAN |
| DNS | ROUTE | LINK, VLAN, ROUTE |
| FIREWALL | ROUTE | LINK, VLAN, ROUTE |
| LOSS | FIREWALL | LINK, VLAN, ROUTE, FIREWALL |
| MTU | FIREWALL | LINK, VLAN, ROUTE, FIREWALL |
| SERVICE | DNS, LOSS, MTU | LINK, VLAN, ROUTE, DNS, FIREWALL, LOSS, MTU |

## Why a pass does not clear an earlier failure

Suppose ROUTE fails, FIREWALL passes and MTU fails. The FIREWALL pass may be a cached result or a test that took another route. MTU still depends on ROUTE, so it stays a symptom. The odd pass is visible in the input for a person to question.

## Why a failure above outranks a gap

A failed check above already gives a place to start. A gap elsewhere cannot take that away. SERVICE with ROUTE failed and DNS UNKNOWN is therefore a symptom, and the DNS gap is still listed.

Without a failure above, a gap matters. The missing result could be the real cause, so the failed check becomes unresolved. Retest the gap first.

## Why there can be several candidates

DNS and FIREWALL branch from ROUTE, and LOSS and MTU branch from FIREWALL. Checks on separate branches cannot explain each other. When two of them fail with everything above them passing, the report names both.

## Gaps

| State | Meaning in the input |
|---|---|
| UNKNOWN | the check was not run or gave no result |
| STALE | a result exists, but the person preparing the document considers it too old |
| CONFLICT | results disagree |

All three have the same effect on the classification. The report keeps the original word, because the next step differs: run the test, repeat it, or find out why the results disagree.

A gap never counts as a failure or as a pass. One gap is enough to stop a path from being CLEAR.

## Decision and order

One candidate is enough for ISOLATE, even with gaps on other branches. A path without a candidate and with a gap is REVIEW. Lists follow the order of the table above, and paths are sorted by id.

Paths are judged separately. Two paths with the same failed check may share a cause, but the document does not say which equipment they share. The tool therefore draws no conclusion.
