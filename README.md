# hivemind-json-db-plugin
<!-- agent-hint
covers: what the package is, how to install it and select it in hivemind-core
source: hivemind_json_database/__init__.py, pyproject.toml
generated: no
verify: XDG_DATA_HOME=$(mktemp -d) XDG_CONFIG_HOME=$(mktemp -d) python3 -c 'import re,sys,json,subprocess as s; t=open(sys.argv[1]).read(); [json.loads(b) for b in re.findall(r"^```json\n(.*?)^```",t,re.S|re.M)]; o=lambda c: s.run([sys.executable,"-c",c],capture_output=True,text=True,check=True).stdout; out=dict(re.findall(r"^```python\n(.*?)^```\n\n```text\n(.*?)^```",t,re.S|re.M)); got={c: "".join(l for l in o(c).splitlines(True) if " - OVOS - " not in l) for c in re.findall(r"^```python\n(.*?)^```",t,re.S|re.M)}; sys.exit(any(got[c]!=w for c,w in out.items()))' README.md
see: docs/index.md
-->

A client database for [hivemind-core](https://github.com/JarbasHiveMind/HiveMind-core) that keeps the client records in one JSON file. Use it when you want to read and edit the records with a text editor.

## Install

A prerelease of hivemind-core installs this plugin as a dependency. To install or upgrade the plugin alone:

```bash
uv pip install -U --prerelease=allow hivemind-json-db-plugin
```

These pages describe version 0.0.9a1 or later. hivemind-core needs Python 3.11 or later.

## Quickstart

```bash
uv venv
. .venv/bin/activate
uv pip install --prerelease=allow hivemind-core hivemind-json-db-plugin
hpm set database hivemind-json-db-plugin
hivemind-core add-client --name kitchen --access-key kitchen-key \
  --password "correct horse battery staple" \
  --allow ovos.utterance.handle --allow recognizer_loop:utterance
```

On an empty store, `add-client` prints:

```text
Database backend: JsonDB
Credentials added to database!

Node ID: 1
Admin Privileges: False
Friendly Name: kitchen
Access Key: kitchen-key
Password: correct horse battery staple
Allowed Message Types: ovos.utterance.handle, recognizer_loop:utterance
```

The commands also print log lines. The output here leaves them out.

A client can send only the bus message types that you allow. The type that the client sends must be in the list.

`hivemind-core listen` starts the server. The server needs an agent that answers the messages: see [Install and run a server](https://github.com/JarbasHiveMind/HiveMind-core/blob/dev/docs/install-and-run.md).

`hpm set` writes the choice to `~/.config/hivemind-core/server.json`. The command also writes a default `agent_protocol`, `binary_protocol` and `network_protocol` block when the file does not hold that block. You can also write the `database` block by hand:

```json
{
  "database": {
    "module": "hivemind-json-db-plugin",
    "hivemind-json-db-plugin": {
      "name": "clients",
      "subfolder": "hivemind-core"
    }
  }
}
```

Restart hivemind-core after you change the backend. The records are in `~/.local/share/hivemind-core/clients.json`. A change of backend does not move the records: see [Move between backends](docs/operations.md#move-between-backends).

When `server.json` names no backend, hivemind-core uses this one only if `clients.json` exists and `clients.db` does not. In all other cases it uses SQLite.

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Overview](docs/index.md) | A Python example and a comparison of the three database backends |
| [Configuration](docs/configuration.md) | Parameters, file paths and encryption |
| [Operations](docs/operations.md) | Backup, restore, repair, moves between backends, revokes and troubleshooting |
| [Architecture](docs/architecture.md) | Record format, read and write behaviour, schema migration and methods |
| [HiveMind community docs: databases](https://jarbashivemind.github.io/HiveMind-community-docs/concepts/databases/) | The database backends in the context of a HiveMind server |

## License

Apache 2.0.
