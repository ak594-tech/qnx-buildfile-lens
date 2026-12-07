[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/ak594-tech/qnx-buildfile-lens/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/ak594-tech/qnx-buildfile-lens/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

# QNX Buildfile Lens

A small, read-only host-side preflight reviewer for a documented subset of QNX SDP 8.0 OS image buildfile text.

## What it checks

QNX Buildfile Lens reports selected text-level issues around value-attribute `=` spacing, adjacent attribute groups, and inline-file boundaries. It can report an explicitly declared `virtual` processor/layout and inventory likely startup and `procnto` lines from a bootstrap-like inline file. Reports are available as human-readable text, JSON, and SARIF.

This is a partial static reviewer, not a complete `mkifs` parser. The tool reads a UTF-8 text file and does not modify it, resolve host paths, inspect binaries or IFS images, or invoke `mkifs`, `qcc`, a QNX SDK, or a target image. It does not prove that a buildfile is accepted by QNX tools, that an image builds or boots, or that a configuration is secure or suitable for a particular board.

## Run locally

Requires Python 3.10 or newer. The tool uses only the Python standard library; no package installation is required for a source checkout.

```sh
python3 -m unittest discover -s tests -v
./qnx-buildfile-lens tests/fixtures/synthetic_example.build
./qnx-buildfile-lens tests/fixtures/synthetic_invalid_syntax.build --format json
./qnx-buildfile-lens tests/fixtures/synthetic_example.build --format sarif
```

The command writes its report to standard output and does not require a network connection. Exit codes are `0` when no implemented error check fires, `1` when one or more implemented error checks fire, and `2` for a usage or input-file error. Warnings and informational findings do not affect the exit code.

## Test evidence and limitations

Both fixtures are original synthetic, grammar-shaped test inputs written for this project. Their placeholder identifiers and command-like tokens are invented; they do not copy QNX sample commands or sample buildfile text. The negative fixture combines selected syntax patterns described in the public documentation as errors. Neither fixture comes from an SDK, BSP, QEMU, device, user build, or copied vendor sample. The tests verify expected behavior on these controlled inputs only.

No real QNX 8.0 buildfile corpus has been tested, and no output has been compared with `mkifs`. No QNX SDK, `mkifs`, `qcc`, QNX image, or target was used for this prototype. The implemented checks are intentionally narrow and may miss valid syntax, unsupported constructs, or other errors; review findings manually and confirm build behavior with QNX tools in an appropriately authorized environment.

## Documentation references

- [QNX SDP 8.0 Buildfile syntax](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html)
- [QNX SDP 8.0 The bootstrap file](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_bootstrap.html)
- [QNX SDP 8.0 OS Image Buildfiles](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile.html)
