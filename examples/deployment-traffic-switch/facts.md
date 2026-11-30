# Stipulated facts for Switchboard

Switchboard is an invented local release selector. A slot is a named place for a release: blue contains v1 and green contains v2. Blue is initially ready and active, green is not ready, and no previous slot is saved.

The fixture uses one HTTPServer bound to 127.0.0.1 at an operating-system-selected port. It handles one request at a time and holds both slots in memory. State is discarded after the server stops.

GET /version returns the selection, its version, the previous slot and both readiness flags. POST /switch/green returns 409 without changing any state if green is not ready or is already selected. Otherwise it saves the active slot as previous, selects green and returns 200.

POST /fixture/green-ready sets green ready without changing the selection. This endpoint is a test control, not a real health probe.

POST /rollback requires a saved, ready previous slot. On success it selects that slot, clears previous and returns 200. Otherwise it returns 409 without changing the state.

The demo leaves blue ready throughout. It deliberately rolls back after observing v2, simulating the operator's decision that v2 is unsuitable. No failure is injected into v2 and no automatic fault detector is implemented.

Run python3 demo.py to execute the complete sequence without a prompt. It prints seven JSON lines, each containing an HTTP status and the selected state, and checks the status, active slot, returned version and previous slot. The command then stops the server and discards all state.

This is a local teaching exercise. It changes no cloud resources, files, DNS records, containers or readlint.com deployment. Use platform rollout tools for a real service.
