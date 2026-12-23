# Demonstration results

Each scenario ran the real command once. PASS means the answer matched the expected one.

## Every check passes

Scenario `clear`: exit 0, PASS.

No failure and no gap, so nothing needs a review.

Path P01: CLEAR

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | PASS | - |
| SERVICE | PASS | - |

## A VLAN failure and everything below it

Scenario `vlan-cascade`: exit 1, PASS.

VLAN is the only failure with no failed check above it. The other six follow from it in this design.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | FAIL | candidate |
| ROUTE | FAIL | symptom |
| DNS | FAIL | symptom |
| FIREWALL | FAIL | symptom |
| LOSS | FAIL | symptom |
| MTU | FAIL | symptom |
| SERVICE | FAIL | symptom |

## A routing failure behind passing checks

Scenario `routing`: exit 1, PASS.

FIREWALL passes between ROUTE and MTU. That pass does not clear the earlier failure, so MTU stays a symptom.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | FAIL | candidate |
| DNS | PASS | - |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | FAIL | symptom |
| SERVICE | PASS | - |

## A firewall failure with a separate DNS pass

Scenario `firewall`: exit 1, PASS.

LOSS, MTU and SERVICE depend on FIREWALL. DNS does not, and it passes.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | FAIL | candidate |
| LOSS | FAIL | symptom |
| MTU | FAIL | symptom |
| SERVICE | FAIL | symptom |

## Two candidates on separate branches

Scenario `dns-and-mtu`: exit 1, PASS.

DNS and MTU sit on separate branches, so neither explains the other. Fixing one may leave SERVICE failing.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | FAIL | candidate |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | FAIL | candidate |
| SERVICE | FAIL | symptom |

## A loss failure on its own

Scenario `loss`: exit 1, PASS.

Nothing above LOSS fails and nothing below it reports a problem.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | PASS | - |
| LOSS | FAIL | candidate |
| MTU | PASS | - |
| SERVICE | PASS | - |

## A stale result above a failure

Scenario `stale`: exit 1, PASS.

The DNS result is too old to use. SERVICE may have failed because of DNS or by itself.

Path P01: REVIEW

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | STALE | gap |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | PASS | - |
| SERVICE | FAIL | unresolved |

## A conflict beside a candidate

Scenario `conflict`: exit 1, PASS.

DNS has contradictory results, and MTU fails with nothing wrong above it. MTU is a candidate, and the DNS gap still needs a new test.

Path P01: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | CONFLICT | gap |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | FAIL | candidate |
| SERVICE | FAIL | symptom |

## Three paths, each judged alone

Scenario `several-paths`: exit 1, PASS.

P02 fails at FIREWALL. That says nothing about P07, where the LINK result is missing.

Path P01: CLEAR

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | PASS | - |
| SERVICE | PASS | - |

Path P02: ISOLATE

| Check | State | Result |
|---|---|---|
| LINK | PASS | - |
| VLAN | PASS | - |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | FAIL | candidate |
| LOSS | FAIL | symptom |
| MTU | PASS | - |
| SERVICE | PASS | - |

Path P07: REVIEW

| Check | State | Result |
|---|---|---|
| LINK | UNKNOWN | gap |
| VLAN | FAIL | unresolved |
| ROUTE | PASS | - |
| DNS | PASS | - |
| FIREWALL | PASS | - |
| LOSS | PASS | - |
| MTU | PASS | - |
| SERVICE | FAIL | symptom |

## One unknown word rejects the document

Scenario `bad-state`: exit 2, PASS.

MAYBE is not one of the five states, so no path gets a result.

Output: `{"error": "INVALID"}`

## Text that is not complete JSON

Scenario `malformed`: exit 2, PASS.

The document stops in the middle.

Output: `{"error": "INVALID"}`

## Totals

Scenarios: 11 PASS, 0 FAIL.

## Limits

- The network, the checks and every result are invented.
- A candidate is a place to look first. It is not a proven cause.
- The dependencies describe this design only. Another network needs its own.
