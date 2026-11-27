# Contributing

Contributions are welcome. Please keep Wine and WinBoat source changes under their existing component licenses and add tests for Lin-to-Win manager behavior.

Before submitting a change:

1. Run `python3 -m unittest discover -s tests -v`.
2. For shell changes, run `for script in scripts/*.sh; do bash -n "$script"; done` on Linux.
3. For runtime changes, build Wine on Linux and report the configure summary and test environment.
4. Do not claim a Windows API, distribution, graphics path, or package works unless you ran the relevant test and state the environment.

Keep user data safe: managed prefix deletion must remain explicit, and builds must not write outside their selected build/staging directories.
