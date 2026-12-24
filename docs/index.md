# hivemind-json-db-plugin documentation
<!-- agent-hint
covers: the reading order of the docs, a library example and the choice of backend
source: hivemind_json_database/__init__.py, pyproject.toml
generated: no
verify: XDG_DATA_HOME=$(mktemp -d) XDG_CONFIG_HOME=$(mktemp -d) python3 -c 'import re,sys,json,subprocess as s; t=open(sys.argv[1]).read(); [json.loads(b) for b in re.findall(r"^```json\n(.*?)^```",t,re.S|re.M)]; o=lambda c: s.run([sys.executable,"-c",c],capture_output=True,text=True,check=True).stdout; out=dict(re.findall(r"^```python\n(.*?)^```\n\n```text\n(.*?)^```",t,re.S|re.M)); got={c: "".join(l for l in o(c).splitlines(True) if " - OVOS - " not in l) for c in re.findall(r"^```python\n(.*?)^```",t,re.S|re.M)}; sys.exit(any(got[c]!=w for c,w in out.items()))' docs/index.md
see: configuration.md
-->

Keep the client records of a HiveMind server in one JSON file that you can read and edit.

The default file is `~/.local/share/hivemind-core/clients.json`.

## Quickstart

```bash
uv venv
. .venv/bin/activate
uv pip install --prerelease=allow hivemind-json-db-plugin
```

The example writes its records to `~/.local/share/hivemind-core/example.json`.

```python
from hivemind_plugin_manager import DatabaseFactory
from hivemind_plugin_manager.database import Client

db = DatabaseFactory.create("hivemind-json-db-plugin", name="example")
db.add_item(Client(client_id=1, api_key="hall-key", name="hall",
                   allowed_types=["ovos.utterance.handle"]))
db.commit()

found = db.get_client_by_api_key("hall-key")
print(found.client_id, found.name, found.allowed_types)

db.delete_item(found)  # revoke
db.commit()
print(db.get_client_by_api_key("hall-key"))
print(db.get_client_by_id(1).api_key, len(db))
```

```text
1 hall ['ovos.utterance.handle']
None
revoked 1
```

The example can also print log lines. The output here leaves them out.

## Pages

| Page | What you get there |
| :--- | :--- |
| [Configuration](configuration.md) | Select the backend, set paths and encryption |
| [Operations](operations.md) | Back up, restore, repair and move the store, and revoke a client |
| [Architecture](architecture.md) | Record format, read and write behaviour, migration and methods |

## Which database backend

| | JSON | SQLite | Redis |
| :--- | :--- | :--- | :--- |
| Package | [`hivemind-json-db-plugin`](https://github.com/JarbasHiveMind/hivemind-json-db-plugin) | [`hivemind-sqlite-database`](https://github.com/JarbasHiveMind/hivemind-sqlite-database) | [`hivemind-redis-database`](https://github.com/JarbasHiveMind/hivemind-redis-database) |
| `database.module` | `hivemind-json-db-plugin` | `hivemind-sqlite-db-plugin` | `hivemind-redis-db-plugin` |
| Storage | one JSON file | one SQLite file | a Redis server or cluster |
| Encryption at rest | optional, password of 16 characters | optional, SQLCipher | none in the plugin |
| A revoke from another process reaches a running server | at the next lookup | at the next lookup | at the next lookup, unless the in-process cache is on |
| Writes of more than one process | on one machine, one at a time | on one machine, one at a time | on more than one machine |
| Default in hivemind-core | only when `clients.json` exists and `clients.db` does not | yes | no |

For a connected client, hivemind-core reads the record again after 5 seconds. A revoke applies to the messages that come after that time. For this, use `hivemind-json-db-plugin` 0.0.8a1 or later. Use `hivemind-redis-database` 0.1.3a1 or later: an earlier release keeps the message types of a revoked client.

