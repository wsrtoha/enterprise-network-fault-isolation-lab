# Review history

## v0.1.0 author checks

The author's AI tooling built this version and ran the checks below. They are author checks. No review by a second AI provider had happened when version 0.1.0 was built, and no Windows run or hosted CI run had taken place.

A mutation spot-check changed `isolate.py` in 30 places, one at a time. The suite caught 29. The remaining change replaced one type check with an equivalent expression and altered no result.

A separate read-only audit pass by the same tooling then tried to break the candidate against its specification. It found no fault in the classification, the schema or the JSON rules. Its findings are listed here with the fixes.

| Finding | Change |
|---|---|
| Ctrl-C while `isolate.py` was loading its modules printed a traceback in 48 of 400 timed runs | Module loading now exits 130 without output. A repeat of 400 runs still had 9 tracebacks from the short time before and after that step, so the limitations name it. `test_ctrl_c_while_modules_load_exits_130` |
| The documents promised no output after Ctrl-C, but an interrupted write can leave part of a line | The README and L-9 now say so. |
| Some texts called a candidate a cause | They now say candidate, and "may leave" where they predicted the result of a repair. |
| A byte that arrives late, just past the limit, had no test | `test_a_late_byte_after_a_full_document_is_still_refused` |
| One failed scenario among passing ones, and a scenario file with the wrong shape, had no test | `test_a_wrong_answer_fails_and_exits_1`, `test_a_scenario_file_of_the_wrong_shape_exits_2` |
| No test started the command with a closed descriptor | `test_closed_descriptors` |
| Removing a comparison, a checksum entry or a planted control from the workflow went unnoticed | `test_the_workflow_is_read_only_and_pinned` now checks those lines. |
| The runner replaced its output stream after a failure without any effect | The code was removed. |
| The README did not state its assumptions together | One sentence added. |
