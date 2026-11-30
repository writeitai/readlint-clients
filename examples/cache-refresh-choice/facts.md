# Revision Shelf: stipulated facts

Revision Shelf is an invented article-preview tool. This exercise compares two independent saved copies of the same source. These rules describe only the local Python fixture.

- Both saved previews begin at v1 at logical second 0. The source becomes v2 at second 2.
- The manual preview changes only when `refresh_manual()` copies the current source. Reading it never refreshes it.
- The timed preview refreshes on a read when at least five logical seconds have passed since it was loaded. A refresh copies the current source and resets that preview's load time. There is no background task.
- Reads occur at seconds 0, 2, 4, 5 and 6. The explicit refresh occurs at second 6, before that read.
- The timed preview therefore shows v2 at second 5. The manual preview shows v1 until the explicit refresh at second 6.
- For this fictional publishing task, the author wants to decide when an edited source becomes visible. Explicit refresh gives that control but leaves the old preview visible indefinitely if the author forgets to refresh.
- The timed alternative saves the author a refresh action but can show a changed source on an expired read without that decision. In this sequence it serves the old v1 for three logical seconds after the edit.
- The clock is injected and changed directly. There is no waiting, network, disk storage, real cache service or persistent state.
- `python3 examples/cache-refresh-choice/refresh.py` runs the complete sequence and prints five JSON lines. Every run starts fresh. Python 3.11 or later is sufficient.

The starting article deliberately leaves out the reason for choosing explicit refresh. The revision adds the alternative and the reason for this task. Neither article describes a real product or a universal cache recommendation. The fixture establishes technical behavior; readlint.com supplies editorial notes about the writing.
