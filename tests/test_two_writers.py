"""Two processes write one store at the same time, and no change is lost."""
import copy
import multiprocessing
import tempfile
import threading

import pytest
from hivemind_plugin_manager.database import Client, KeyInUseError

from hivemind_json_database import JsonDB

ROUNDS = 40


@pytest.fixture(params=[None, "a 16 byte secret"], ids=["plain", "encrypted"])
def store(request, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return request.param


def _open(store):
    return JsonDB(password=store)



def _edit(db, client_id, change):
    """Read, change and write until no other writer was in between."""
    while True:
        old = db.get_client_by_id(client_id)
        new = copy.deepcopy(old)
        change(new)
        if db.replace_item_if_unchanged(old, new):
            return True


def add(db, i, who):
    return db.insert_item(Client(0, f"{who}-{i}"))


def add_same_key(db, i, who):
    try:
        return db.insert_item(Client(0, f"key-{i}", name=who))
    except KeyInUseError:
        return None


def touch(db, i, who):
    return db.touch_item(i, f"key-{i}", 9.0)


def revoke(db, i, who):
    return db.delete_item(Client(i, f"key-{i}")) and db.commit()


def grant(db, i, who):
    return _edit(db, i, lambda c: c.allowed_types.append("speak"))


def note(db, i, who):
    return _edit(db, i, lambda c: c.metadata.update({who: i}))


def _worker(store, step, who, barrier, queue, prepare):
    prepare()
    results = []
    try:
        db = _open(store)
        for i in range(1, ROUNDS + 1):
            barrier.wait(60)
            results.append(step(db, i, who))
    except Exception as e:
        barrier.abort()
        results = e
    queue.put((who, results))


def _together(store, first, second, prepare=lambda: None):
    """Run the two steps in two processes, ``ROUNDS`` times at the same moment."""
    context = multiprocessing.get_context("fork")
    barrier, queue = context.Barrier(2), context.Queue()
    processes = [context.Process(target=_worker, args=(store, step, who, barrier, queue, prepare))
                 for step, who in ((first, "a"), (second, "b"))]
    for process in processes:
        process.start()
    results = dict(queue.get(timeout=120) for _ in processes)
    for process in processes:
        process.join(10)
    for result in results.values():
        assert isinstance(result, list), repr(result)
    return results["a"], results["b"], _open(store)


def _fill(store):
    db = _open(store)
    for i in range(1, ROUNDS + 1):
        assert db.insert_item(Client(0, f"key-{i}")) == i


def test_each_new_client_gets_its_own_id(store):
    a, b, db = _together(store, add, add)
    assert sorted(a + b) == list(range(1, 2 * ROUNDS + 1))
    assert {c.api_key: c.client_id for c in db} == {
        f"{who}-{i}": ids[i - 1] for who, ids in (("a", a), ("b", b))
        for i in range(1, ROUNDS + 1)}


def test_one_access_key_gets_one_client(store):
    a, b, db = _together(store, add_same_key, add_same_key)
    assert all((x is None) != (y is None) for x, y in zip(a, b))
    assert len(list(db)) == ROUNDS


def test_a_revoke_is_final(store):
    _fill(store)
    _, revoked, db = _together(store, touch, revoke)
    assert all(revoked)
    assert {c.api_key for c in db} == {"revoked"}


def test_last_seen_and_a_grant_are_both_kept(store):
    _fill(store)
    _, _, db = _together(store, touch, grant)
    assert [(c.last_seen, c.allowed_types) for c in db] == [(9.0, ["speak"])] * ROUNDS


def test_two_changes_of_one_field_are_both_kept(store):
    _fill(store)
    _, _, db = _together(store, note, note)
    assert {c.client_id: c.metadata for c in db} == {
        i: {"a": i, "b": i} for i in range(1, ROUNDS + 1)}


# --- one writer

def test_the_new_id_is_above_each_id(store):
    db = _open(store)
    for i in (1, 2, 7):
        assert db.add_item(Client(i, f"key-{i}")) and db.commit()
    assert db.insert_item(Client(1, "new", metadata={"x": [1]})) == 8
    assert db.delete_item(Client(8, "new")) and db.commit()
    assert db.insert_item(Client(0, "newer")) == 9
    assert [c.api_key for c in sorted(_open(store), key=lambda c: c.client_id)] == [
        "key-1", "key-2", "key-7", "revoked", "newer"]


def test_a_changed_or_missing_row_is_not_replaced(store):
    db = _open(store)
    db.insert_item(Client(0, "key", name="n", last_seen=1.0))
    old = db.get_client_by_id(1)
    new = copy.deepcopy(old)
    new.name = "new"
    assert db.touch_item(1, "key", 9.0)
    assert db.replace_item_if_unchanged(old, new)
    row = _open(store).get_client_by_id(1)
    assert (row.name, row.last_seen) == ("new", 9.0)
    assert db.get_client_by_api_key("key").name == "new"

    new.name = "newer"
    assert not db.replace_item_if_unchanged(old, new)
    assert not db.replace_item_if_unchanged(Client(5, "x"), Client(5, "x", name="y"))
    with pytest.raises(ValueError):
        db.replace_item_if_unchanged(old, Client(2, "key"))
    assert [c.name for c in _open(store)] == ["new"]


def test_touch_needs_the_access_key(store):
    db = _open(store)
    db.insert_item(Client(0, "key"))
    assert not db.touch_item(1, "other", 9.0)
    assert not db.touch_item(2, "key", 9.0)
    assert [c.last_seen for c in _open(store)] == [-1]


def test_two_services_with_their_own_temporary_directory(store):
    """The lock of json_database is in the temporary directory."""
    def own_temporary_directory():
        tempfile.tempdir = tempfile.mkdtemp()

    a, b, _ = _together(store, add, add, prepare=own_temporary_directory)
    assert sorted(a + b) == list(range(1, 2 * ROUNDS + 1))


def test_an_older_version_that_writes_is_kept_out(store):
    """It takes only the lock in the temporary directory."""
    db = _open(store)
    done = threading.Event()
    thread = threading.Thread(
        target=lambda: (db.insert_item(Client(0, "key")), done.set()))
    with _open(store)._db.lock:
        thread.start()
        assert not done.wait(0.5)
    assert done.wait(10)


def test_a_change_that_waits_for_commit_is_saved_too(store):
    db = _open(store)
    db.add_item(Client(3, "waits"))
    assert db.insert_item(Client(0, "key")) == 4
    assert {c.client_id for c in _open(store)} == {3, 4}


def test_a_store_that_can_not_be_written_raises(store, monkeypatch):
    db = _open(store)
    db.insert_item(Client(0, "key"))

    def fail(payload):
        raise OSError("disk full")

    monkeypatch.setattr(db, "_atomic_write_locked", fail)
    with pytest.raises(OSError):
        db.insert_item(Client(0, "new"))
    with pytest.raises(OSError):
        db.touch_item(1, "key", 9.0)
    assert [(c.api_key, c.last_seen) for c in db] == [("key", -1)]


def test_a_reader_makes_no_lock_file(store, tmp_path):
    assert list(_open(store)) == []
    assert not list(tmp_path.rglob("*.lock"))


def test_a_client_can_not_take_the_key_of_another_one(store):
    db = _open(store)
    db.insert_item(Client(0, "key"))
    db.insert_item(Client(0, "other"))
    old = db.get_client_by_id(1)
    new = copy.deepcopy(old)
    new.api_key = "other"
    with pytest.raises(KeyInUseError):
        db.replace_item_if_unchanged(old, new)
    assert sorted(c.api_key for c in _open(store)) == ["key", "other"]

    assert db.delete_item(Client(2, "other")) and db.commit()
    assert db.replace_item_if_unchanged(old, new)
    assert db.get_client_by_api_key("other").client_id == 1
    assert db.get_client_by_api_key("key") is None


def take_key(db, i, who):
    """Two clients get the same new access key, each one in its process."""
    old = db.get_client_by_id({"a": 2 * i - 1, "b": 2 * i}[who])
    new = copy.deepcopy(old)
    new.api_key = f"shared-{i}"
    try:
        return db.replace_item_if_unchanged(old, new)
    except KeyInUseError:
        return False


def test_one_new_access_key_goes_to_one_client(store):
    db = _open(store)
    for i in range(2 * ROUNDS):
        db.insert_item(Client(0, f"key-{i}"))
    a, b, db = _together(store, take_key, take_key)
    assert all(x != y for x, y in zip(a, b))
    keys = [c.api_key for c in db]
    assert all(keys.count(f"shared-{i}") == 1 for i in range(1, ROUNDS + 1))


def test_the_mark_of_a_revoked_client_is_not_an_access_key(store):
    db = _open(store)
    with pytest.raises(ValueError, match="not an access key"):
        db.insert_item(Client(0, "revoked"))
    assert list(_open(store)) == []


def test_two_clients_can_be_revoked_with_a_replace(store):
    db = _open(store)
    for i in (1, 2):
        db.insert_item(Client(0, f"key-{i}"))
        old = db.get_client_by_id(i)
        assert db.replace_item_if_unchanged(old, Client(i, "revoked"))
    assert [c.api_key for c in _open(store)] == ["revoked"] * 2
