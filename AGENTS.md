# AGENTS.md — `hivemind-json-db-plugin`

A client database for hivemind-core that keeps the client records in one JSON
file. It implements the `AbstractDB` contract of hivemind-plugin-manager on
json_database. The entry point is `hivemind-json-db-plugin` in the
`hivemind.database` group. User docs start at `docs/index.md`.

## Map

- `hivemind_json_database/__init__.py`: the `JsonDB` dataclass, all the logic.
- `hivemind_json_database/version.py`: written by the release workflow. Do not edit.
- `tests/`: unit tests. `tests/e2e/`: migration and `allow-msg` tests with hivemind-core.
- `docs/`: `configuration.md`, `operations.md`, `architecture.md`.

## Set up and test

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[test,integration]"
PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest tests -q
```

The `allow-msg` test runs the `hivemind-core` command that it finds on `PATH`.

## Rules for the code

- hivemind-core resolves access keys through this class on each connection. A
  lookup that fails returns no client. Never return a default or permissive record.
- Each `Client` field must survive `add_item`, `commit` and a reload.
- `add_item` deep-copies the record, so a later change by the caller does not
  reach the store. Keep that.
- `commit` merges per record and per field under the store lock. A change from
  another instance must survive it.
- A schema change needs an idempotent step in `migrate` and a test that runs it twice.
- A regression test fails before the fix and passes after it.

## Rules for dependencies and git

- Use `uv`. Use floor pins, no lockfile, no install from git.
- `hivemind-plugin-manager<1.0.0` and `json_database<2.0.0` are the existing caps.
- Work on a branch from `dev`. Open a draft pull request into `dev`.
- Use conventional commits. `feat:` is only for a feature that a user can see.
- Each pull request body starts with the AI disclosure line when an agent wrote it.
