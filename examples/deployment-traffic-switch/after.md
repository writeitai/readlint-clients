# Explain a release switch in Switchboard

Switchboard is an invented release selector for a local deployment exercise. Its two slots are named places for releases: blue contains v1 and green contains v2. Blue starts ready and active. Green starts not ready, and no previous slot is saved.

A tutorial reader needs to see what happens when a new release cannot be selected. This exercise keeps the working blue selection while green is not ready, then demonstrates a deliberate switch and rollback. Keeping the previous slot lets the exercise return to v1 without reconstructing its state.

Read `demo.py`, then run `python3 demo.py` from this example directory. The script starts a temporary HTTP server on 127.0.0.1 at a port chosen by the operating system. It stores both slots and their readiness flags in memory. The command runs the complete sequence below without waiting for input and prints one JSON line per stage, including the HTTP status and selected state.

## A rejected switch leaves v1 selected

The first POST to `/switch/green` returns 409 because green is not ready. The active slot stays blue, the selected version stays v1 and previous stays null. The failed attempt does not remove either slot or save a rollback target.

POST `/fixture/green-ready` sets green's readiness flag to true. This is an explicit test control, not a health probe. It leaves blue selected, so making green ready and choosing it remain separate actions.

## Choose v2 and observe the selection

The next POST to `/switch/green` selects green and saves blue as previous. GET `/version` returns v2. Blue remains ready and available as the rollback target. A repeated switch to already active green returns 409 without overwriting previous.

## Choose rollback after observing v2

For this exercise, decide that the observed v2 is unsuitable. The script sends POST `/rollback`, which requires a saved previous slot that is ready. It selects blue and clears previous, so the following GET `/version` returns v1. A rollback without a previous slot returns 409 and leaves the selection unchanged.

This exercise makes rollback a deliberate action. It injects no fault into v2 and does not detect failures automatically. The demo keeps blue ready throughout. It stops the server and discards all state when it finishes.

Use your deployment platform's own rollout and rollback tools for a real service. Switchboard is a local teaching fixture with two in-memory slots, not a cloud deployment procedure. The example makes its selection rules visible so you can check whether a tutorial explains them before presenting its commands.
