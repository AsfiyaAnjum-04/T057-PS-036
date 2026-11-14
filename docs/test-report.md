# Test report

The official sample pack provides no expected-output answer key. The test suite is built from BR-01 through BR-12 and the supplied scenario descriptions. Checks below were run with the bundled Python 3.12.14 runtime.

- `python -m compileall -q src tests`: passed.
- Pytest availability: `python -m pytest` could not start because pytest is not installed in the bundled runtime (`No module named pytest`).
- Test functions: **23 passed, 0 failed** using an offline compatibility runner that invoked the pytest-style test functions and their `fixture`/`raises` needs. This does not claim that the pytest runner itself was executed.
- Supplied sample command stream: CLI completed successfully. It wrote 55 passenger fare rows, 47 PNR event rows, and 30 availability rows (data rows, excluding headers) under `output/`.
- Official output comparison: **not available; no answer key was supplied**.

To run the project suite under pytest locally, install the test extra with `python -m pip install -e ".[test]"` and run `python -m pytest`.

