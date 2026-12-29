# Progress

Machine: owner's Windows 10 PC (neither Codespaces nor Mac). The Mac precautions of CLAUDE.md
are applied: everything runs in containers, nothing is installed globally.

## Step 1: Foundations (done)

Observed results:
- `docker compose up -d` from a fresh local clone: `postgres` healthy, `migrate` exited 0.
- Database after migration: 15 equipment rows, 120 interventions, 3 spaces.
- `scripts/ci.sh`: Python 3 passed, Java 3 passed, web 1 passed and built.
  The first web run failed with a network `ECONNRESET` in `npm ci`; the retry passed.
- The workflow file was not checked: `actionlint` not run yet, and GitHub Actions needs a push.

## Open problems and deviations

- `data/sources.yaml` is empty: no public document was downloaded. The owner must approve the
  candidates and their terms of use.
- `.claude/hooks/block_push.py` is called with `python3`, which is only the Microsoft Store stub on
  this PC, so the hook does not block anything here. Nothing was pushed.
- The kit was delivered as a zip with the spec at the root; it was extracted into the layout of
  SPEC section 14. The original files are excluded through `.git/info/exclude`.
- Commit identity (repository only): the GitHub no-reply address already used in the owner's
  public commits, instead of the work address set globally.

## Next action

Step 2: minimal RAG in Python.
