"""The store file changes, or is damaged, behind an open JsonDB.

``hivemind-core`` runs its commands in one process and its server in another.
Both open the same store file.
"""
import pytest
from hivemind_plugin_manager.database import Client
from json_database.crypto import encrypt_as_json

import hivemind_json_database
from hivemind_json_database import JsonDB

PASSWORD = "0123456789abcdef"


@pytest.fixture(params=[None, PASSWORD], ids=["plain", "encrypted"])
def password(request):
    return request.param


@pytest.fixture
def open_db(tmp_path, monkeypatch):
    monkeypatch.setattr(hivemind_json_database, "xdg_data_home",
                        lambda: str(tmp_path))
    (tmp_path / "hivemind-core").mkdir()
    return lambda password=None: JsonDB(password=password)


@pytest.fixture
def store(tmp_path):
    return tmp_path / "hivemind-core" / "clients.json"


@pytest.fixture
def encrypted_store(tmp_path):
    return tmp_path / "hivemind-core" / "clients.ejson"


def add(db, client_id, api_key, **kwargs):
    db.add_item(Client(client_id=client_id, api_key=api_key, **kwargs))
    assert db.commit()


def keys_on_disk(open_db, password=None):
    return {c.client_id: c.api_key for c in open_db(password)}


def test_running_server_refuses_a_key_revoked_by_another_process(open_db, password):
    add(open_db(password), 1, "kitchen")
    add(open_db(password), 2, "hall")
    server = open_db(password)
    assert server.get_client_by_api_key("kitchen").client_id == 1

    cli = open_db(password)
    cli.delete_item(cli.get_client_by_id(1))
    assert cli.commit()

    assert server.get_client_by_api_key("kitchen") is None
    assert server.refresh(1).api_key == "revoked"
    assert server.get_client_by_api_key("hall").client_id == 2


def test_running_server_finds_a_client_added_by_another_process(open_db, password):
    add(open_db(password), 1, "kitchen")
    server = open_db(password)
    assert len(server) == 1

    add(open_db(password), 2, "hall")

    assert len(server) == 2
    assert [c.api_key for c in server] == ["kitchen", "hall"]
    assert server.get_client_by_api_key("hall").client_id == 2


def test_refresh_keeps_a_change_that_is_not_committed(open_db):
    add(open_db(), 1, "kitchen", allowed_types=["speak"])
    server = open_db()
    client = server.get_client_by_api_key("kitchen")
    client.last_seen = 42.0
    server.update_item(client)

    cli = open_db()
    granted = cli.get_client_by_id(1)
    granted.allowed_types.append("recognizer_loop:utterance")
    cli.update_item(granted)
    assert cli.commit()

    seen = server.get_client_by_id(1)
    assert seen.last_seen == 42.0
    assert seen.allowed_types == ["speak", "recognizer_loop:utterance"]
    assert server.commit()
    stored = open_db().get_client_by_id(1)
    assert stored.last_seen == 42.0
    assert stored.allowed_types == ["speak", "recognizer_loop:utterance"]


def test_update_with_a_client_read_before_the_revoke_does_not_restore_it(open_db):
    """hivemind-core keeps a Client for some seconds and then updates it."""
    add(open_db(), 1, "kitchen")
    server = open_db()
    held = server.get_client_by_api_key("kitchen")

    cli = open_db()
    cli.delete_item(cli.get_client_by_id(1))
    assert cli.commit()
    assert server.get_client_by_id(1).api_key == "revoked"

    held.last_seen = 42.0
    server.update_item(held)
    assert server.get_client_by_api_key("kitchen") is None
    assert server.commit()
    assert keys_on_disk(open_db) == {1: "revoked"}


def test_unchanged_file_is_not_read_again(open_db, monkeypatch):
    add(open_db(), 1, "kitchen")
    server = open_db()
    server.get_client_by_api_key("kitchen")
    reads = []
    real = JsonDB._read_store_locked
    monkeypatch.setattr(JsonDB, "_read_store_locked",
                        lambda self: reads.append(1) or real(self))
    for _ in range(10):
        assert server.get_client_by_api_key("kitchen").client_id == 1
    assert reads == []


@pytest.mark.parametrize("damaged", [
    '{"1": {"client_id": 1',      # cut short
    '["kitchen"]',                # not a client store
    '{"1": "kitchen"}',           # no client record
])
def test_damaged_file_is_refused_at_start_and_kept(open_db, store, damaged):
    store.write_text(damaged)
    with pytest.raises(RuntimeError, match="clients.json"):
        open_db()
    assert store.read_text() == damaged


def test_file_damaged_behind_a_running_server(open_db, store):
    add(open_db(), 1, "kitchen")
    add(open_db(), 2, "hall")
    server = open_db()
    client = server.get_client_by_api_key("kitchen")
    good = store.read_text()

    store.write_text(good[:-20])
    client.last_seen = 42.0
    assert server.update_item(client) is False
    server.commit()
    assert store.read_text() == good[:-20]
    for read in (lambda: server.get_client_by_api_key("hall"),
                 lambda: server.get_client_by_id(2), lambda: server.refresh(2),
                 lambda: len(server), lambda: list(server), server.sync):
        with pytest.raises(RuntimeError, match="clients.json"):
            read()

    store.write_text(good)
    assert server.get_client_by_api_key("hall").client_id == 2
    assert server.get_client_by_api_key("kitchen").client_id == 1


@pytest.mark.parametrize("password", ["0123456789abcde", "0123456789abcdefg"],
                         ids=["15-characters", "17-characters"])
def test_invalid_password_length_is_refused(open_db, password):
    with pytest.raises(ValueError, match="password must be exactly 16 characters"):
        open_db(password)


def test_16_character_password_opens_encrypted_store(open_db, encrypted_store):
    records = {"1": {"client_id": 1, "api_key": "kitchen"}}
    encrypted_store.write_text(encrypt_as_json(PASSWORD, records), encoding="utf-8")
    assert keys_on_disk(open_db, PASSWORD) == {1: "kitchen"}


def test_wrong_password_is_refused_and_keeps_the_file(open_db, encrypted_store):
    add(open_db(PASSWORD), 1, "kitchen")
    before = encrypted_store.read_bytes()
    with pytest.raises(RuntimeError, match="clients.ejson"):
        open_db("fedcba9876543210")
    assert encrypted_store.read_bytes() == before
    assert keys_on_disk(open_db, PASSWORD) == {1: "kitchen"}


def test_encrypted_contents_without_a_password_are_kept(
        open_db, store, encrypted_store):
    add(open_db(PASSWORD), 1, "kitchen")
    encrypted_store.rename(store)
    before = store.read_bytes()
    with pytest.raises(RuntimeError, match="clients.json"):
        open_db()
    assert store.read_bytes() == before


@pytest.mark.parametrize("damaged", [
    "{}",
    "[]",
    "cut",
    "\n",
])
def test_encrypted_file_that_does_not_decrypt_is_refused_and_kept(
        open_db, encrypted_store, damaged):
    if damaged == "cut":
        add(open_db(PASSWORD), 1, "kitchen")
        damaged = encrypted_store.read_text()[:-20]
    encrypted_store.write_text(damaged)
    with pytest.raises(RuntimeError, match="clients.ejson"):
        open_db(PASSWORD)
    assert encrypted_store.read_text() == damaged


@pytest.mark.parametrize("create_empty_file", [True, False])
def test_first_start(open_db, password, store, encrypted_store, create_empty_file):
    if create_empty_file:
        (encrypted_store if password else store).touch()
    db = open_db(password)
    db.sync()
    assert len(db) == 0
    add(db, 1, "kitchen")
    assert keys_on_disk(open_db, password) == {1: "kitchen"}


def test_file_with_comments_still_accepts_a_commit(open_db, store):
    store.write_text('// clients\n{"1": {"client_id": 1, "api_key": "kitchen"}}')
    add(open_db(), 2, "hall")
    assert keys_on_disk(open_db) == {1: "kitchen", 2: "hall"}


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85"])
def test_line_separator_in_a_value_is_not_damage(open_db, password, separator):
    """A satellite chooses the key that hivemind-core stores in metadata."""
    server = open_db(password)
    add(server, 1, "kitchen")
    add(server, 2, "hall", metadata={"intercom_pubkey": f"a{separator}b"})

    cli = open_db(password)
    assert cli.get_client_by_api_key("hall").metadata == {
        "intercom_pubkey": f"a{separator}b"}
    cli.delete_item(cli.get_client_by_id(2))
    assert cli.commit()
    assert server.get_client_by_api_key("hall") is None
    assert server.get_client_by_api_key("kitchen").client_id == 1


def test_commit_fails_when_the_file_is_damaged_after_the_change(open_db, store):
    add(open_db(), 1, "kitchen")
    server = open_db()
    server.add_item(Client(client_id=2, api_key="hall"))
    store.write_text("{")
    assert server.commit() is False
    assert store.read_text() == "{"


def test_client_held_while_the_file_is_damaged_does_not_undo_a_revoke(
        open_db, store):
    add(open_db(), 1, "kitchen")
    server = open_db()
    held = server.get_client_by_api_key("kitchen")
    cli = open_db()
    cli.delete_item(cli.get_client_by_id(1))
    assert cli.commit()
    good = store.read_text()

    store.write_text("{")
    with pytest.raises(RuntimeError):
        server.get_client_by_api_key("kitchen")
    held.last_seen = 42.0
    server.update_item(held)
    store.write_text(good)
    server.update_item(held)
    assert server.commit()
    assert keys_on_disk(open_db) == {1: "revoked"}


def fail_one_write(db, monkeypatch):
    def full_disk(payload):
        monkeypatch.undo()
        raise OSError("No space left on device")
    monkeypatch.setattr(db, "_atomic_write_locked", full_disk)


@pytest.mark.parametrize("read_again", [True, False])
def test_revoke_can_be_repeated_after_a_failed_commit(
        open_db, tmp_path, read_again):
    add(open_db(), 1, "kitchen")
    cli = open_db()
    client = cli.get_client_by_id(1)
    with pytest.MonkeyPatch.context() as patch:
        fail_one_write(cli, patch)
        cli.delete_item(client)
        assert cli.commit() is False
    if read_again:
        client = cli.get_client_by_api_key("kitchen")
        assert client.client_id == 1
    cli.delete_item(client)
    assert cli.commit()
    assert keys_on_disk(open_db) == {1: "revoked"}


def test_update_with_a_held_client_can_be_repeated_after_a_failed_commit(open_db):
    add(open_db(), 1, "kitchen")
    db = open_db()
    client = db.get_client_by_id(1)
    client.name = "Kitchen"
    with pytest.MonkeyPatch.context() as patch:
        fail_one_write(db, patch)
        db.update_item(client)
        assert db.commit() is False
    db.update_item(client)
    assert db.commit()
    assert open_db().get_client_by_id(1).name == "Kitchen"


def test_sync_writes_the_pending_changes(open_db, password):
    """hivemind-core's migrate-db calls add_item and then only sync."""
    db = open_db(password)
    db.add_item(Client(client_id=1, api_key="kitchen"))
    db.sync()
    assert keys_on_disk(open_db, password) == {1: "kitchen"}


def test_sync_raises_when_the_changes_cannot_be_saved(open_db):
    db = open_db()
    db.add_item(Client(client_id=1, api_key="kitchen"))
    with pytest.MonkeyPatch.context() as patch:
        fail_one_write(db, patch)
        with pytest.raises(RuntimeError, match="clients.json"):
            db.sync()
