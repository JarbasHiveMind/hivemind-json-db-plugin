"""End-to-end: a real JsonDB backend, driven through a live hivemind-core
policy chain in a hivescope topology, proving that a blacklist folded into
``Client.metadata`` by the v1→v2 schema migration is injected into the OVOS
session by ``OVOSAgentPolicy``.

This is the cross-repo seam the unit tests cannot cover on their own:

    legacy skill_blacklist column  --(plugin migrate)-->  Client.metadata
        --(OVOSAgentPolicy)-->  session.blacklisted_skills

Requires the policy stack (hivemind-core policy chain + OVOSAgentPolicy);
skipped when it is not installed.
"""
import importlib.util
import json
import tempfile
import time
from unittest import mock

import pytest

# Cross-repo deps absent from the DB plugin's own CI — skip the whole module
# there; it runs in the integration env that pins the policy stack + hivescope.
pytest.importorskip("hivemind_core.policy")
pytest.importorskip("hivemind_json_database")
pytest.importorskip("hivemind_ovos_agent_plugin")
pytest.importorskip("hivescope")

def _hivescope_supports_db_injection() -> bool:
    """The master-side real-DB injection needs hivescope's MasterNode.create
    to accept a ``db=`` argument (added in hivescope > 0.3.0a1)."""
    if importlib.util.find_spec("hivescope") is None:
        return False
    import inspect
    from hivescope.node import MasterNode
    return "db" in inspect.signature(MasterNode.create).parameters


_HAS_POLICY = (
    importlib.util.find_spec("hivemind_core.policy") is not None
    and importlib.util.find_spec("hivemind_ovos_agent_plugin") is not None
)
pytestmark = [
    pytest.mark.skipif(
        not _HAS_POLICY, reason="needs hivemind-core policy chain + OVOSAgentPolicy"
    ),
    pytest.mark.skipif(
        not _hivescope_supports_db_injection(),
        reason="needs hivescope MasterNode.create(db=...) (> 0.3.0a1)",
    ),
]

from hivemind_bus_client.message import HiveMessage, HiveMessageType  # noqa: E402
from ovos_bus_client.message import Message  # noqa: E402
from hivemind_core.database import ClientDatabase  # noqa: E402
from hivescope.topology import TopologyBuilder  # noqa: E402
from hivescope.assertions import assert_session_blacklists_injected  # noqa: E402

_JSON_PLUGIN = "hivemind-json-db-plugin"


class _HivescopeDBAdapter:
    """Bridges hivescope's ``register_satellite`` (which passes
    ``can_escalate``/``can_propagate``/``can_broadcast`` to ``add_client``)
    to the real ``ClientDatabase`` whose ``add_client`` does not take them.
    Everything else delegates straight to the backing ClientDatabase, so the
    policy chain resolves real clients from the real sqlite plugin.
    """

    def __init__(self, cdb):
        object.__setattr__(self, "_cdb", cdb)

    def add_client(self, name, key, password=None, admin=False,
                   crypto_key=None, allowed_types=None, metadata=None,
                   intent_blacklist=None, skill_blacklist=None,
                   message_blacklist=None, can_escalate=True,
                   can_propagate=True, can_broadcast=True):
        # crypto_key is accepted-and-dropped: released hivescope still passes it
        # via register_satellite, but the real ClientDatabase no longer takes it
        # (v3-Noise-only flag-day). See HiveMind-core#315.
        result = self._cdb.add_client(
            name=name, key=key, admin=admin, allowed_types=allowed_types,
            password=password, metadata=metadata,
            intent_blacklist=intent_blacklist, skill_blacklist=skill_blacklist,
            message_blacklist=message_blacklist,
        )
        # JsonDB persists on context-exit; hivescope calls add_client bare, so
        # commit now to survive the sync()/reload() the connect check performs.
        store = getattr(getattr(self._cdb, "db", None), "_db", None)
        if store is not None and hasattr(store, "store"):
            store.store()
        return result

    def __getattr__(self, item):
        return getattr(object.__getattribute__(self, "_cdb"), item)

    def __iter__(self):
        return iter(self._cdb)

    def __len__(self):
        return len(self._cdb)

    def __enter__(self):
        return self._cdb.__enter__()

    def __exit__(self, *a):
        return self._cdb.__exit__(*a)


def _reset_resolution_cache(hm_protocol):
    """Invalidate any cached pre-migration user resolution on every live
    connection so the policy re-reads the freshly-migrated metadata."""
    for attr in ("clients", "connections", "_clients", "_connections"):
        reg = getattr(hm_protocol, attr, None)
        if isinstance(reg, dict):
            for conn in reg.values():
                if hasattr(conn, "invalidate_user"):
                    conn.invalidate_user()


def _seed_legacy_blacklist(db, api_key: str, skills):
    """Rewrite a connected client's record into the legacy v1 shape: the
    blacklist lives in a top-level ``skill_blacklist`` key and the on-disk
    schema sentinel is rolled back to v1, exactly what an operator's DB
    looks like before the plugin upgrade runs.
    """
    for cid, rec in list(db._db.items()):
        if isinstance(rec, dict) and rec.get("api_key") == api_key:
            rec["skill_blacklist"] = skills
            db._db[cid] = rec
    db._db.store()
    db._write_schema_version(1)


def test_migrated_skill_blacklist_reaches_session():
    tmp = tempfile.mkdtemp()
    # JsonStorageXDG resolves its path lazily, so keep xdg patched for the
    # whole test, and commit the fresh (empty) store so reads don't raise
    # DatabaseNotCommitted before the first client is registered.
    patcher = mock.patch("hivemind_json_database.xdg_data_home", return_value=tmp)
    patcher.start()
    cdb = ClientDatabase(config={
        "module": _JSON_PLUGIN,
        _JSON_PLUGIN: {"name": "clients", "subfolder": "hivemind-core"},
    })
    # hivemind-plugin-manager bundles a default JsonDB under the same
    # ``hivemind-json-db-plugin`` entry-point name, which can win the factory
    # lookup. Pin this repo's JsonDB explicitly so we exercise its migration.
    from hivemind_json_database import JsonDB
    cdb.db = JsonDB(name="clients", subfolder="hivemind-core")
    cdb.db._db.store()

    b = TopologyBuilder()
    m = b.add_master("M0", db=_HivescopeDBAdapter(cdb), require_crypto=False)
    s = b.add_satellite(
        "S0", upstream=m, is_admin=False,
        allowed_types=["recognizer_loop:utterance"],
    )
    b.start_all()
    try:
        key = s.identity.access_key

        # Operator's DB carried a legacy top-level blacklist; the plugin
        # migration folds it into metadata on the next open/upgrade.
        _seed_legacy_blacklist(cdb.db, key, ["skill-weather"])
        cdb.db.migrate(from_version=1)
        # the read path folds a legacy key too, so look at the stored record
        with open(cdb.db._db.path, encoding="utf-8") as f:
            stored = [r for r in json.load(f).values() if r["api_key"] == key]
        assert [r.get("skill_blacklist") for r in stored] == [None]
        assert stored[0]["metadata"]["skill_blacklist"] == ["skill-weather"]
        _reset_resolution_cache(m.hm_protocol)

        seen = []
        m.agent_protocol.bus.on("recognizer_loop:utterance", seen.append)
        s.send(HiveMessage(
            HiveMessageType.BUS,
            payload=Message("recognizer_loop:utterance",
                            {"utterances": ["what is the weather"]}),
        ))

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not seen:
            time.sleep(0.02)
        assert seen, "utterance never reached the agent bus"

        assert_session_blacklists_injected(
            m, s,
            msg_type="recognizer_loop:utterance",
            expected_skills=["skill-weather"],
        )
    finally:
        b.stop_all()
        patcher.stop()


def test_connected_client_is_denied_after_a_revoke(tmp_path, monkeypatch):
    """``hivemind-core delete-client`` runs in another process. A client that
    is connected at that time must not reach the agent any more."""
    monkeypatch.setattr("hivemind_json_database.xdg_data_home",
                        lambda: str(tmp_path))
    config = {"module": _JSON_PLUGIN, _JSON_PLUGIN: {"name": "clients"}}
    topic = "recognizer_loop:utterance"
    b = TopologyBuilder()
    m = b.add_master("M0", db=_HivescopeDBAdapter(ClientDatabase(config=config)),
                     require_crypto=False)
    s = b.add_satellite("S0", upstream=m, is_admin=False, allowed_types=[topic])
    b.start_all()
    try:
        seen = []
        m.agent_protocol.bus.on(
            topic, lambda msg: seen.append(msg.data["utterances"][0]))

        def say(text):
            s.send(HiveMessage(HiveMessageType.BUS, payload=Message(
                topic, {"utterances": [text]})))
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and text not in seen:
                time.sleep(0.02)

        say("before")
        assert seen == ["before"]

        with ClientDatabase(config=config) as cli:
            assert cli.delete_client(s.identity.access_key)
        time.sleep(5.5)  # hivemind-core reads the row again after 5 seconds
        say("after")
        assert seen == ["before"]
    finally:
        b.stop_all()


def test_migrate_db_to_this_backend_writes_the_clients(tmp_path, monkeypatch):
    from click.testing import CliRunner
    from hivemind_core.scripts import hmcore_cmds

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    source = "hivemind-sqlite-db-plugin"
    with ClientDatabase(config={"module": source}) as db:
        for key in ("key-a", "key-b"):
            db.add_client(key, key)
    result = CliRunner().invoke(
        hmcore_cmds, ["migrate-db", "--from", source, "--to", _JSON_PLUGIN])
    assert result.exit_code == 0, result.output

    store = tmp_path / "data" / "hivemind-core" / "clients.json"
    records = json.loads(store.read_text(encoding="utf-8"))
    assert {k: r["api_key"] for k, r in records.items()} == {
        "1": "key-a", "2": "key-b"}
