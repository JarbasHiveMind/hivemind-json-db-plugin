# JSON database architecture
<!-- agent-hint
covers: how the plugin stores records, writes them and migrates them
source: hivemind_json_database/__init__.py, pyproject.toml
generated: no
verify: XDG_DATA_HOME=$(mktemp -d) XDG_CONFIG_HOME=$(mktemp -d) python3 -c 'import re,sys,json,subprocess as s; t=open(sys.argv[1]).read(); [json.loads(b) for b in re.findall(r"^```json\n(.*?)^```",t,re.S|re.M)]; o=lambda c: s.run([sys.executable,"-c",c],capture_output=True,text=True,check=True).stdout; out=dict(re.findall(r"^```python\n(.*?)^```\n\n```text\n(.*?)^```",t,re.S|re.M)); got={c: "".join(l for l in o(c).splitlines(True) if " - OVOS - " not in l) for c in re.findall(r"^```python\n(.*?)^```",t,re.S|re.M)}; sys.exit(any(got[c]!=w for c,w in out.items()))' docs/architecture.md
see: index.md
-->

`JsonDB` implements the `AbstractDB` contract of [hivemind-plugin-manager](https://github.com/JarbasHiveMind/hivemind-plugin-manager) on [json_database](https://github.com/TigreGotico/json_database). Its class is `hivemind_json_database.JsonDB`. Its entry point is `hivemind-json-db-plugin` in the `hivemind.database` group.

## Record format

```json
{
  "1": {
    "allowed_types": ["ovos.utterance.handle"],
    "api_key": "hall-key",
    "can_broadcast": true,
    "can_escalate": true,
    "can_propagate": true,
    "client_id": 1,
    "description": "",
    "is_admin": false,
    "last_seen": -1,
    "metadata": {},
    "name": "hall",
    "password": null
  }
}
```

The record is the `Client` object. hivemind-core also puts key material for a client in `metadata`, for example a derived Noise PSK.

## Reads

The plugin loads the whole file into memory. `search_by_value("client_id", x)` is a direct lookup. A search on another field looks at each record.

Each lookup, count and iteration first checks the inode, the size and the times of the file. When one of them changed, the plugin reads the file again and keeps the changes that are not committed. A start and a lookup read a missing file or a file of zero bytes as an empty store, plain or encrypted.

A damaged file raises `RuntimeError`, at start and at each lookup. An empty result would tell a client that its key is invalid.

## Writes

`add_item` changes memory only. `commit()` writes the file:

1. It takes the store lock and reads the file again.
2. For each record that this instance changed, it keeps the changed fields and takes the other fields from the file.
3. It writes a temporary file and renames it over the store, so a reader never sees half a file.

A `commit()` with no change writes nothing. A store file that the plugin creates has mode `0600`, and a write keeps the mode of an existing file. If another process removed a record that this instance changed, `commit()` writes the record back.

You can read a `Client`, and then another process can change its record. When you pass the same object to `add_item`, it writes only the fields that you changed. An update of `last_seen` thus does not restore a revoked key.

When `commit()` fails, it returns `False`, logs the error and drops the changes. Make the changes again.

`insert_item`, `replace_item_if_unchanged` and `touch_item` save at once. They also save the pending changes of `add_item`. When the file cannot be read or written, they raise an error. Each one reads the file, compares and writes under one lock, so two processes cannot lose a change of each other. `add_item` does not have this protection: two processes that add a client with it can choose the same `client_id`, and one record then replaces the other.

The lock is a file next to the store, with `.lock` after the file name: `clients.json.lock`, or `clients.ejson.lock` for an encrypted store. When the store path is a symlink, the lock is next to the target of the link. Keep it in place while a process uses the store. The plugin also holds the lock of `json_database`, a file in the temporary directory, because older versions of the plugin use only that one. An older process is kept out when it has the same temporary directory. If it has another one, for example in a service with its own `/tmp`, its write can still replace a change. Restart each process after an upgrade.

## Schema migration

At start, the plugin compares the number in `<name>.schema_version` with the schema version of hivemind-plugin-manager, which is `2`. When the number is lower, or the file is missing, the plugin migrates the records and writes the version file.

The step from version 1 to version 2 moves `intent_blacklist` and `skill_blacklist` into `metadata` and keeps a value that is there already. It removes `message_blacklist`. A second run changes nothing.

## Methods

| Method | Behaviour |
| :--- | :--- |
| `add_item(client)` | Puts a deep copy of the record in memory under `client_id`. Returns `False` when the file is damaged, else `True`. |
| `delete_item(client)` | Replaces the record with a revoked record (`api_key="revoked"`). The id is not used again. |
| `update_item(client)` | Same as `add_item`. |
| `replace_item(old, new)` | Revokes `old`, then adds `new`. |
| `insert_item(client)` | Stores the client under a new id and returns the id. Raises `KeyInUseError` when another client holds the access key. |
| `replace_item_if_unchanged(old, new)` | Writes `new` when the record still equals `old`, `last_seen` excepted. Returns `False` when it changed. Raises `KeyInUseError` when another client holds the new access key. |
| `touch_item(client_id, api_key, last_seen)` | Writes only `last_seen`, when the record holds `api_key`. Returns `False` when it does not. |
| `search_by_value(key, value)` | Returns the records with an exact match, revoked ones included. |
| `get_client_by_id`, `get_client_by_api_key` | Return one client or `None`. |
| `len(db)`, iteration | Count and list all records, revoked ones included. |
| `sync()` | Writes the pending changes, then reads the file again. Raises `RuntimeError` when it cannot. |
| `commit()` | Writes the changes. Returns `False` and logs the error if the write fails. |
| `migrate(from_version)` | Runs the schema migration. The constructor calls it. |

---
[← Operations](operations.md) · [Home](index.md)
