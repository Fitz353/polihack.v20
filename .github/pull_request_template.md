## What and why
<!-- One or two sentences. Which part of docs/product.md does this implement? -->

Roadmap phase / area: 

## How to check it
<!-- Commands to run or screens to click through. -->

## Checklist
- [ ] Ran the checks for the area I touched (backend / agent2: `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest`; frontend: `npm run lint && npm test && npm run build`)
- [ ] Tests cover the main path (bug fix: a test that fails without the fix)
- [ ] Real data only: no faked results; mocks only in `frontend/src/mocks/`, listed here
- [ ] Read the whole diff: no secrets, no unrelated changes, no leftovers
- [ ] New dependencies, shared-file changes (pyproject, package.json, compose, migrations, config, policy, API shapes): listed here
- [ ] Docs updated if behavior, commands or decisions changed

## New dependencies / shared files / mocks
<!-- None, or list them. -->
