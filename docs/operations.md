# Operate the JSON database
<!-- agent-hint
covers: how to back up, restore, edit, repair and move the store, and revoke a client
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

With the one client of the [quickstart](../README.md#quickstart), the command prints:

```text
1	kitchen	false
```

To list the names of the administrators:

```bash
jq -r '.[] | select(.is_admin) | .name' clients.json
```

To list the clients that can send one message type:

```bash
jq -r '.[] | select(.allowed_types | index("ovos.utterance.handle")) | .name' clients.json
```

`hivemind-core list-clients` shows the clients with their access keys and passwords. It works with an encrypted store too.

## Back up and restore

Copy `clients.json` and `clients.schema_version` together. An encrypted store is `clients.ejson`. A copy of a live store is complete, because the plugin replaces the file in one step.

To restore, stop hivemind-core, copy the two files back and start it again. If you have no `clients.schema_version`, delete the one in place. The plugin then runs the migration again, which is safe.

## Edit by hand

1. Stop hivemind-core.
2. Back up the file.
3. Edit it. The file is one JSON object. Each key is a `client_id` as a string.
4. Check it: `python3 -m json.tool clients.json`.
5. Start hivemind-core.

Each record needs `client_id` (an integer) and `api_key` (a string). The `client_id` must be equal to the key of the record. The plugin reads a field that `Client` does not have as a `metadata` entry.

## Repair a damaged store

The plugin does not start with a damaged store, and it does not overwrite the file. A running server raises an error at each lookup until the file is good again. A store file of zero bytes is an exception: the plugin reads it as an empty store, plain or encrypted, and the next change writes over it.

Stop hivemind-core before you work on the file. A running server reads a missing file or a file of zero bytes as an empty store, and it refuses each client.

1. Copy the damaged file to a safe place.
2. If you have a backup, restore it.
3. If you have no backup, find the first error with `python3 -m json.tool clients.json`. Repair the file in a text editor.
4. If you cannot recover one record, replace it with a revoked record, for example `"3": {"client_id": 3, "api_key": "revoked"}`. Do not remove it. hivemind-core gives a client that you add the record count plus one as its `client_id`.
5. Start hivemind-core.

If you cannot repair the file, move it away. The store then has no clients. Add each client again with `hivemind-core add-client`. Keep the `database` block in `server.json`: without it, hivemind-core selects SQLite.

You cannot repair an encrypted store by hand. Restore a backup, or move the file away.

## Move between backends

`hivemind-core migrate-db` copies the clients from one backend to another. Without options, it copies the JSON store to SQLite:

```bash
hivemind-core migrate-db
```

To copy a SQLite store to JSON:

```bash
hivemind-core migrate-db --from hivemind-sqlite-db-plugin --to hivemind-json-db-plugin
```

This list describes hivemind-core 5.4.15a1 or later:

- It leaves the source in place and does not change `server.json`. Set `database.module` to the target backend, then restart hivemind-core.
- It reads only the default `name` and `subfolder`, and no other setting. It does not read an encrypted store.
- With no source file, it prints `Migrated 0 client(s)` and exits with code 0. An encrypted JSON source gives the same result when `clients.json` does not exist. Check the count.
- A client that the target holds keeps the values of the target. `--replace` makes the source win.
- Without `--replace`, it stops when the target holds another access key under the same `client_id`. It also stops when the target holds the same access key under another `client_id`.

For an encrypted store, or for another `name` or `subfolder`, use a script. This script copies the plain JSON store into an encrypted one. Stop hivemind-core before you run it. Change the plugin names and their arguments for your case:

```python
from hivemind_plugin_manager import DatabaseFactory

src = DatabaseFactory.create("hivemind-json-db-plugin")
dst = DatabaseFactory.create("hivemind-json-db-plugin",
                             password="0123456789abcdef")
if len(dst):
    raise SystemExit("the target holds clients: use an empty target")
for client in src:
    dst.add_item(client)
if not dst.commit():
    raise SystemExit("the target was not saved")
print(len(src), len(dst))
```

After this copy, add the password to `server.json` and start hivemind-core. Then delete `clients.json`, which holds the passwords in plain text.

Copy each record, revoked ones included. If you leave records out, a client that you add can replace an old one. For a Redis source, use `hivemind-redis-database` 0.1.3a1 or later. An earlier release does not list revoked clients.

## Revoke a client on a running server

```bash
hivemind-core delete-client 1
```

The command asks you to confirm. It revokes each record that holds the access key of that client.

A running server needs no restart. Each lookup compares the store file with the last load, and reads the file again when it changed. The server refuses a connection with the revoked key. For a connected client, the server reads the record again after 5 seconds. A message that comes after that time does not reach the agent.

This needs `hivemind-json-db-plugin` 0.0.8a1 or later. With an earlier release, restart the server after a revoke.

A client that you add needs no restart. Allow its message types, for example for the client 2:

```bash
hivemind-core allow-msg ovos.utterance.handle recognizer_loop:utterance 2
```

## Troubleshooting

| Symptom | Cause and action |
| :--- | :--- |
| `RuntimeError: cannot read the client store <path>` | The file is damaged, the password is wrong, or this user cannot read the file. With plugin release 0.0.8a1 and `json_database` 1.0.8a1 or later, an encrypted file of zero bytes also gives this error at start: upgrade to 0.0.9a1 or later. The file did not change. For a `PermissionError` in the message, run the command as the user that owns the store. For the other causes, see [Repair a damaged store](#repair-a-damaged-store). |
| `PermissionError` at start | With `json_database` 1.0.8a1 or later, this user cannot read an encrypted store. Run the command as the user that owns the store. |
| `ValueError` at start | The configured password does not have exactly 16 characters. Use a 16-character password and restart. This validation happens before the store is accessed. |
| The log says `Failed to save <path>` | The plugin cannot write the store, and it drops the change. Check the folder permissions and the disk space. Then make the change again. |
| The server refuses each client | The store file is missing or has zero bytes, or you added a password and `<name>.ejson` holds no clients. For a file of zero bytes, stop hivemind-core and restore a backup. |
| `KeyError: "'hivemind-json-db-plugin' not found. Available plugins: [...]"` | The package is not installed in the environment that runs hivemind-core. |
| The migration runs at each start | The plugin cannot write `<name>.schema_version`. Fix the folder permissions. |

---
[← Configuration](configuration.md) · [Home](index.md) · [Architecture →](architecture.md)
