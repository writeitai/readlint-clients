# Choose a release in Switchboard

Attempt green first. If the reply is 409, leave blue selected and inspect the returned state. Do not remove blue when green is not ready. Once green is ready, switch and keep the previous selection for rollback.

Run `python3 demo.py` from this example directory. It performs the first attempt, changes the fixture's readiness flag, switches, observes the selected version and rolls back. The command runs the whole sequence without waiting for input. Each JSON line contains a stage, an HTTP status and the selected state.

The first POST to `/switch/green` returns 409 because green is not ready. The active slot stays blue, the selected version stays v1 and previous stays null. POST `/fixture/green-ready` then sets green's flag to true. It does not select green. Another POST to `/switch/green` selects green and saves blue as previous. GET `/version` now returns v2. The blue slot still exists.

Switchboard is an invented release selector. A slot is a named place for a release: blue contains v1 and green contains v2. The script starts a temporary HTTP server on 127.0.0.1 at a port chosen by the operating system. It stores the two slots and their readiness flags in memory. Initially blue is ready and active, green is not ready and previous is null. This is a local teaching fixture, not a cloud deployment.

For this exercise, decide that the observed v2 is unsuitable. POST `/rollback` selects the saved previous slot only if that slot is ready. It then clears previous. GET `/version` returns v1 again. A rollback with no previous slot returns 409 and leaves the selection unchanged. The demo keeps blue ready throughout. It stops the server and discards all state when it finishes.
