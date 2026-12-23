# Known limitations

These limits apply to version 0.1.0.

| ID | Limitation |
|---|---|
| L-1 | All data is synthetic. The tool has not been compared with real networks or real incidents. |
| L-2 | The dependencies are fixed and fictional. Real networks have other dependencies, parallel links and routes around a firewall. |
| L-3 | A candidate is not a proven cause. A failed check can itself be wrong. |
| L-4 | Two faults in one chain show up as one candidate. After the first repair, test again and run the tool on the new results. |
| L-5 | CLEAR means that all eight checks passed. It does not mean that the network is healthy. |
| L-6 | The tool trusts each state as given. It cannot see that a PASS is old or that two results disagree. |
| L-7 | Nothing connects one path with another, even when the same check fails on all of them. |
| L-8 | Partial failures, intermittent faults and timing are not modeled. |
| L-9 | If standard output fails partway, the reader may hold an incomplete line. The same can happen after Ctrl-C during the write. Exit 3 or 130 is the only reliable sign. |
| L-10 | Python can fail before `isolate.py` starts, for example when standard input is a directory. Python then prints its own message and exit code. Ctrl-C behaves the same way while Python starts, while it compiles and loads `isolate.py`, or while it shuts down. |
| L-11 | The program waits as long as the sender keeps the stream open. It has no timeout. |
| L-12 | A killed demonstration run can leave partial output behind. Ctrl-C after the last file is written leaves the complete output. |
