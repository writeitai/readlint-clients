# Keep an article preview

Revision Shelf is an invented article-preview tool. It saves a copy of an article so a reviewer can read it. An author can edit the source while the saved preview still shows the earlier version.

The preview begins at v1. At logical second 2, the author changes the source to v2. Reading the saved preview still returns v1. The author calls `refresh_manual()` at second 6 to copy the current source into the saved preview. The next read returns v2.

Run `python3 examples/cache-refresh-choice/refresh.py` from the example repository root. The script runs the full sequence and prints the source version and both saved preview versions. Its clock advances directly, so it never waits between reads. Every run starts with fresh in-memory state.

Keep the source and the saved preview separate. Editing the source changes the article the author is working on. Calling `refresh_manual()` changes the article a reviewer sees.
