# Check a documentation change before publishing it

A broken link in a setup guide can stop a reader from finishing installation.
Checking a private copy of the changed site helps an author catch that link
before readers see the change.

Cedar is a fictional tool that builds a private preview of a documentation site.
The preview is a copy of the site that only the author and their reviewers can
open. Authors can test the changed page there without changing the site readers use.

Run `cedar preview docs/` to build the files in the docs directory. The command
prints a private preview address. Open that address and follow each link on the
changed page. If a link fails, fix its target and build the preview again.

A preview is useful here because the author can check the rendered page,
including its links, before the change reaches readers. Reading the source alone
does not show whether a link points to a page that the site actually builds.

After a teammate reviews the preview, merge the change to publish the updated
documentation. Building the preview alone does not publish anything.
