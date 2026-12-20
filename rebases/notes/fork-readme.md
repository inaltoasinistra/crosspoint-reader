# Fork README

Keep the README layer independent of firmware features. Preserve the upstream README with a rename-only commit
from `README.md` to `README.upstream.md`, then add the fork's `README.md` in a separate commit. This lets Git
carry upstream edits through the rename on each rebase.

If a conflict occurs, take `README.upstream.md` from `README.md` at the run's pinned upstream base. Keep the fork's
feature registry and the link to `README.upstream.md` at the top of `README.md`. Verify both files after replay:
the upstream copy must match the new base, and the registry describes available features, not a specific profile.
