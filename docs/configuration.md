# Configure the JSON database
<!-- agent-hint
covers: how to select the backend and which parameters it takes
source: hivemind_json_database/__init__.py, pyproject.toml
generated: no
verify: XDG_DATA_HOME=$(mktemp -d) XDG_CONFIG_HOME=$(mktemp -d) python3 -c 'import re,sys,json,subprocess as s; t=open(sys.argv[1]).read(); [json.loads(b) for b in re.findall(r"^```json\n(.*?)^```",t,re.S|re.M)]; o=lambda c: s.run([sys.executable,"-c",c],capture_output=True,text=True,check=True).stdout; out=dict(re.findall(r"^```python\n(.*?)^```\n\n```text\n(.*?)^```",t,re.S|re.M)); got={c: "".join(l for l in o(c).splitlines(True) if " - OVOS - " not in l) for c in re.findall(r"^```python\n(.*?)^```",t,re.S|re.M)}; sys.exit(any(got[c]!=w for c,w in out.items()))' docs/configuration.md
see: operations.md
-->

This page tells you how to select the backend, where it puts the file and how to encrypt the file.

## Example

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

Put this block in `~/.config/hivemind-core/server.json`, then restart hivemind-core. `hpm set database hivemind-json-db-plugin` sets `database.module` for you. With hivemind-plugin-manager 0.13.1a1 or later, the command changes no other block of the file.

hivemind-core gives the keys of the `hivemind-json-db-plugin` block to the plugin as parameters. Put only the parameters of the next table there.

## Parameters

| Parameter | Default | Effect |
| :--- | :--- | :--- |
| `name` | `"clients"` | File name without the extension. |
| `subfolder` | `"hivemind-core"` | Folder below `$XDG_DATA_HOME`. |
| `password` | `None` | A value that is not empty encrypts the store. It must have exactly 16 ASCII characters. |

## Paths

The store is `$XDG_DATA_HOME/<subfolder>/<name>.json`. When `XDG_DATA_HOME` is not set, the root is `~/.local/share`. A second file, `<name>.schema_version`, holds the schema version.

To move the store, set `XDG_DATA_HOME` for the server and for each `hivemind-core` command, or change `subfolder`. For another location, put a symlink at the store path. The plugin writes through the link and keeps it.

Give two servers on one host different `name` or `subfolder` values.

## Encryption

```json
{
  "database": {
    "module": "hivemind-json-db-plugin",
    "hivemind-json-db-plugin": {
      "name": "clients",
      "password": "0123456789abcdef"
    }
  }
}
```

Replace the password with your own 16 ASCII characters. A non-empty password of another length raises a `ValueError` with a descriptive message during initialization, before the store is accessed ([issue 43](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/43)).

- The encrypted store is `<name>.ejson`, not `<name>.json`. It is a JSON object with `ciphertext`, `tag` and `nonce` fields.
- The cipher is AES-GCM with the 16-character key, on zlib-compressed data.
- A password on an existing installation opens an empty `<name>.ejson`. It does not read or remove `<name>.json`. [Operations](operations.md#move-between-backends) shows how to copy the records.
- With a wrong password, the plugin fails at start with a `RuntimeError` that names the file. The file does not change.
- You cannot recover a lost password, and you cannot change the password in place.
- `server.json` holds the password. Restrict who can read that file.

---
[Home](index.md) · [Operations →](operations.md)
