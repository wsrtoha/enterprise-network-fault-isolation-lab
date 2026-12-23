# Security

## What a run can do

One run of `isolate.py` reads at most 32769 bytes from standard input and writes one line to standard output. It opens no other file for data, starts no process and uses no network. The rules ignore the clock and the environment. Tests check this with a Python audit hook and a review of the source.

`demo/run_demo.py` starts `isolate.py` as a child process. With `--output` it also creates one new directory with two files.

## Untrusted input

- Input is treated as hostile text. Size and nesting are bounded before the JSON decoder runs.
- Any malformed byte, duplicate key, wrong type or unknown state rejects the whole document.
- Error messages are fixed strings. Input never reaches an error message.
- A valid report repeats only path ids, check names and gap states. Each comes from a short fixed form or list.

The Python interpreter and the checkout are trusted. A changed `isolate.py` or a hostile interpreter is out of scope.

## What a report must not be used for

Do not connect the output to an automatic change. A candidate tells a person where to look first. It gives no permission to change a device.

## Reporting a problem

Open an issue in this repository. Use invented paths like those in `examples/`. Please leave out real addresses, host names, topologies, configurations and logs.
