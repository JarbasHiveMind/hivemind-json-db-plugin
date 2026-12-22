# Operate the JSON database
<!-- agent-hint
covers: how to back up, restore, edit, move and repair the store
source: hivemind_json_database/__init__.py, pyproject.toml
generated: no
verify: XDG_DATA_HOME=$(mktemp -d) XDG_CONFIG_HOME=$(mktemp -d) python3 -c 'import re,sys,json,subprocess as s; t=open(sys.argv[1]).read(); [json.loads(b) for b in re.findall(r"^```json\n(.*?)^```",t,re.S|re.M)]; o=lambda c: s.run([sys.executable,"-c",c],capture_output=True,text=True,check=True).stdout; out=dict(re.findall(r"^```python\n(.*?)^```\n\n```text\n(.*?)^```",t,re.S|re.M)); got={c: "".join(l for l in o(c).splitlines(True) if " - OVOS - " not in l) for c in re.findall(r"^```python\n(.*?)^```",t,re.S|re.M)}; sys.exit(any(got[c]!=w for c,w in out.items()))' docs/operations.md
see: architecture.md
-->

This page covers the daily work on the store file. The records hold passwords in plain text, so protect the file and its copies.

## Look at the records

```bash
cd ~/.local/share/hivemind-core
jq -r '.[] | [.client_id, .name, .is_admin] | @tsv' clients.json
```

```text
1	kitchen	false
```

`hivemind-core list-clients` shows the same clients with their access keys and passwords. It works with an encrypted store too.

## Back up and restore

Copy `clients.json` and `clients.schema_version` together. An encrypted store is `clients.ejson`. A copy of a live store is complete, because the plugin replaces the file in one step.

To restore, stop hivemind-core, copy the two files back and start it again. If you have no `clients.schema_version`, delete the one in place. The plugin then runs the migration again, which is safe.

## Edit by hand

1. Stop hivemind-core.
2. Back up the file.
3. Edit it. The file is one JSON object with a key for each `client_id`.
4. Check it: `python3 -m json.tool clients.json`.
5. Start hivemind-core.

Each record needs `client_id` (a number) and `api_key` (a string). The plugin moves a field that `Client` does not have into `metadata`.

## Move between backends

To copy a JSON store to SQLite, use hivemind-core:

```bash
hivemind-core migrate-db
```

This command leaves the source in place and does not change `server.json`. Set the new `database.module`, then restart. It reads only the default `name` and `subfolder` and no password.

Do not use `migrate-db` with `--to hivemind-json-db-plugin`. It reports success and writes nothing ([HiveMind-core issue 427](https://github.com/JarbasHiveMind/HiveMind-core/issues/427)). Use this script, and change the two plugin names and their arguments for your case:

```python
from hivemind_plugin_manager import DatabaseFactory

src = DatabaseFactory.create("hivemind-sqlite-db-plugin")
dst = DatabaseFactory.create("hivemind-json-db-plugin")
for client in src:
    dst.add_item(client)
dst.commit()
print(len(src), len(dst))
```

Copy every record, revoked ones included. hivemind-core gives a new client the record count plus one as its `client_id`. If you leave records out, a new client can replace an old one. A Redis source does not list revoked clients, so this script leaves them out ([hivemind-redis-database issue 64](https://github.com/JarbasHiveMind/hivemind-redis-database/issues/64)).

## Revoke a client on a running server

`hivemind-core delete-client` changes the file. A running server keeps the old records in memory until it writes its own next change, for example a last-seen time. Until then it can accept the revoked key ([issue 41](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/41)). Restart the server when the revoke must apply at once.

A new client needs no restart: the WebSocket transport reads the file again when it sees an unknown access key.

## Troubleshooting

| Symptom | Cause and action |
| :--- | :--- |
| The database is empty and the log says `Error loading json` | The file is damaged. Stop the server and restore a backup before any write. The next write replaces the damaged file ([issue 44](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/44)). |
| `AssertionError` at start | The password does not have 16 characters. |
| `ValueError: MAC check failed` | The password is wrong. |
| `DatabaseNotCommitted` from `sync()` | The store file does not exist ([issue 42](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/42)). |
| `KeyError: 'hivemind-json-db-plugin' not found` | The package is not installed in the environment that runs hivemind-core. |
| The migration runs at each start | The plugin cannot write `<name>.schema_version`. Fix the folder permissions. |

---
[← Configuration](configuration.md) · [Home](index.md) · [Architecture →](architecture.md)
