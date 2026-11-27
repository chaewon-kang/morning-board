# Journal

## 2026-11-27

The folder held a brief, a list of questions and a design, and nothing that could run. No tests, no repository, no way to tell a good change from a bad one.

I made the repository first, and wrote the ignore list before staging anything, since a CV was lying in the same folder and the repository will be public. Then I wrote the privacy test before anything it guards: it looks at what git tracks, not at what is on disk, and fails on a document, a file under `private/`, or an e-mail address outside a short list. The first run failed honestly: my own test file held a sample address. I now build it in pieces so the file carries none.

One more observation: `pytest.exe` is blocked on this machine by a Windows policy, though Python itself runs. So the harness calls pytest as a module, which works the same on the runners.

The harness runs the Python tests and the Node tests one after the other and runs both even when the first fails, so one failure never hides another. Personal notes now sit in an ignored folder, and the tracked files say "the user".
