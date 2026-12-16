# Agent rules

## Build and test

    python -m pip install pytest numpy scipy
    PYTHONPATH=. python -m pytest

Tests that need GDAL skip when it is not installed.

## Where to work

Stay in this working tree. The checkout under `localrepo` stays on `main` and is only the source for new worktrees.

## Branches

The directory you were started in picks your branch prefix:

- a path containing `\agents\claude\` or `/agents/claude/` → `claude/…`
- a path containing `\agents\grok-bot\` or `/agents/grok-bot/` → `grok-bot/…`
- a path containing `\agents\grok-build\` or `/agents/grok-build/` → `grok-build/…`
- any other checkout, including a cloud clone → that session’s own prefix (`cursor/…` for a Grok Build cloud session)

Start each task from current main:

    git fetch origin
    git switch -c <prefix>/<task> origin/main

Do not commit to main. Open a pull request. Do not merge until PierreD says "merge."

## Push

Push with `git push -u origin HEAD`.

Keep `push.default` at `simple`. The `*/workspace` branches track `origin/main` on purpose, and a bare `git push` is refused.
