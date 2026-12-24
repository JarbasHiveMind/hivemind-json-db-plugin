import copy
import json
import os
import threading
import weakref
from tempfile import mkstemp
from hivemind_plugin_manager.database import Client, AbstractDB, cast2client
from ovos_utils.log import LOG
from ovos_utils.xdg_utils import xdg_data_home
from typing import Union, Iterable, List, Optional
from json_database import JsonStorageXDG, EncryptedJsonStorageXDG
from json_database.crypto import decrypt_from_json, encrypt_as_json
from json_database.utils import load_commented_json
from dataclasses import dataclass


class _EncryptedStore(EncryptedJsonStorageXDG):
    """A zero-byte file is a first start, not a file that does not decrypt."""

    def load_local(self, path):
        if os.path.isfile(path) and not os.path.getsize(path):
            return
        super().load_local(path)


@dataclass
class JsonDB(AbstractDB):
    """HiveMind Database implementation using JSON files."""
    name: str = "clients"
    subfolder: str = "hivemind-core"
    password: Optional[str] = None

    def __post_init__(self):
        # guards the in-memory records and the bookkeeping below, because a
        # lookup can replace them when the file changes
        self._lock = threading.RLock()
        self._dirty = set()
        self._baseline = {}
        # id() of a live handed-out Client -> the record it was built from
        self._handed_out = {}
        # (Client reference, record it was built from) of the updates since
        # the last commit
        self._updated = []
        extension = "ejson" if self.password else "json"
        try:
            if self.password:
                self._db = _EncryptedStore(encrypt_key=self.password,
                                           name=self.name,
                                           subfolder=self.subfolder,
                                           xdg_folder=xdg_data_home(),
                                           extension=extension)
            else:
                self._db = JsonStorageXDG(self.name,
                                          subfolder=self.subfolder,
                                          xdg_folder=xdg_data_home(),
                                          extension=extension)
        except (LookupError, TypeError, ValueError) as e:
            path = os.path.join(xdg_data_home(), self.subfolder,
                                f"{self.name}.{extension}")
            raise RuntimeError(
                f"cannot read the client store {path}: the file is damaged"
                f"{' or the password is wrong' if self.password else ''}. "
                f"The file was not changed.") from e
        LOG.debug(f"json database path: {self._db.path}")
        with self._db.lock:
            self._file_state = self._stat_store()
            records = self._read_store_locked()  # raises on a damaged file
        self._db.clear()
        self._db.update(records)
        self._maybe_migrate()

    def _stat_store(self) -> Optional[tuple]:
        """Identity of the store file contents, ``None`` when it is missing."""
        try:
            st = os.stat(self._db.path)
        except OSError:
            return None
        return st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

    def _refresh_records(self) -> None:
        """Load the store file again if another process changed it.

        Every read calls this, so a client that ``hivemind-core
        delete-client`` revokes is refused at the next lookup. An unchanged
        file costs one ``stat``. A damaged file raises: the records in
        memory can hold a revoked key, and an empty result would tell a
        client that its key is invalid.
        """
        if self._stat_store() == self._file_state:
            return
        with self._db.lock:
            self._file_state = self._stat_store()
            try:
                records = self._read_store_locked()
            except RuntimeError:
                self._file_state = ()  # equals no stat result: read again
                raise
        for cid in self._dirty:
            on_disk = records.get(cid)
            if on_disk is None:
                records[cid] = self._db[cid]
            else:
                records[cid] = self._merge_record(
                    self._db[cid], self._baseline[cid], on_disk)
                self._baseline[cid] = on_disk
        self._db.clear()
        self._db.update(records)

    def _schema_version_path(self) -> str:
        """Sibling file next to the JSON store, kept out-of-band so the
        store's dict shape stays unchanged (keys are still client_ids).
        """
        return os.path.join(os.path.dirname(self._db.path),
                            f"{self.name}.schema_version")

    def _read_schema_version(self) -> int:
        path = self._schema_version_path()
        try:
            with open(path, "r", encoding="utf-8") as f:
                return int(f.read().strip() or "1")
        except (FileNotFoundError, ValueError, OSError):
            return 1

    def _write_schema_version(self, version: int) -> None:
        path = self._schema_version_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(str(int(version)))
        except OSError as e:
            LOG.warning("JsonDB: failed to write schema_version sentinel: %s", e)

    def _maybe_migrate(self) -> None:
        """Run schema migration if the on-disk version is behind
        ``SCHEMA_VERSION``. Tolerates older HPM that predates the constant.
        """
        target = getattr(AbstractDB, "SCHEMA_VERSION", 1)
        stored = self._read_schema_version()
        if stored < target:
            LOG.info("JsonDB: migrating schema v%d -> v%d", stored, target)
            self.migrate(from_version=stored)
            self._write_schema_version(target)

    def migrate(self, from_version: int) -> None:
        """Migrate stored client records to the current ``SCHEMA_VERSION``.

        Idempotent and crash-safe: a partial migration re-run produces
        the same final state. A record with no legacy top-level keys is
        left untouched.

        v1 -> v2: fold each record's top-level ``intent_blacklist`` /
        ``skill_blacklist`` values into the record's ``metadata`` dict
        (``setdefault`` — explicit metadata values are never clobbered),
        then remove the legacy top-level keys. ``message_blacklist``
        is purged outright (the field is not part of the ``Client``
        data model); any residual ``metadata["message_blacklist"]``
        from a prior migration run is also stripped. The store is
        committed once at the end.
        """
        if from_version >= 2:
            return
        legacy_keys = ("intent_blacklist", "skill_blacklist")
        changed_any = False
        for client_id, record in list(self._db.items()):
            if not isinstance(record, dict):
                continue
            metadata = record.get("metadata") if isinstance(
                record.get("metadata"), dict) else {}
            changed = False
            # Strip message_blacklist outright (top-level + metadata).
            if "message_blacklist" in record:
                record.pop("message_blacklist", None)
                changed = True
            if metadata.pop("message_blacklist", None) is not None:
                changed = True
            for lk in legacy_keys:
                if lk in record:
                    val = record.pop(lk)
                    changed = True
                    if val and lk not in metadata:
                        metadata[lk] = list(val) if isinstance(
                            val, (list, tuple)) else val
            if changed:
                record["metadata"] = metadata
                self._db[str(client_id)] = record
                changed_any = True
        if changed_any:
            try:
                self._db.store()
            except Exception as e:
                LOG.error("JsonDB: failed to persist migration: %s", e)

    def sync(self):
        """Write the pending changes, then read the file again.

        Raises:
            RuntimeError: the changes cannot be saved, or the file is
                damaged. hivemind-core's ``migrate-db`` calls ``sync()``
                and not ``commit()``, so a failure must not be silent.
        """
        with self._lock:
            if not self._commit_locked():
                raise RuntimeError(f"cannot save {self._db.path}")
            self._file_state = ()  # equals no stat result: always read
            self._refresh_records()

    def add_item(self, client: Client) -> bool:
        """
        Add a client to the JSON database.

        Args:
            client: The client to be added.

        Returns:
            True if the addition was successful, False otherwise.
        """
        # Deep copy to break aliasing: dict(client.__dict__) is shallow, so
        # mutable fields (metadata dict, intent/skill/message/allowed lists)
        # would otherwise reference caller state and pick up later mutations
        # on the next commit. Snapshot once on insert.
        client_data = copy.deepcopy(client.__dict__)
        cid = str(client.client_id)
        with self._lock:
            try:
                self._refresh_records()
            except RuntimeError as e:
                LOG.error(f"Failed to add client: {e}")
                return False
            current = self._db.get(cid)
            if cid not in self._dirty:
                # first change to this record since the last commit: keep the
                # pre-change record as the merge baseline
                self._baseline[cid] = current
                self._dirty.add(cid)
            # The caller can hold a Client from before a change by another
            # process. Take only the fields the caller changed, or an update
            # of last_seen would restore a revoked key.
            handed_out = self._handed_out.get(id(client))
            if handed_out is not None:
                self._updated.append((weakref.ref(client), handed_out))
                self._handed_out[id(client)] = client_data
            self._db[cid] = self._merge_record(
                client_data, handed_out if current else None, current)
        return True

    def search_by_value(self, key: str, val: Union[str, bool, int, float]) -> List[Client]:
        """
        Search for clients by a specific key-value pair in the JSON database.

        Args:
            key: The key to search by.
            val: The value to search for.

        Returns:
            A list of clients that match the search criteria.
        """
        with self._lock:
            self._refresh_records()
            if key == "client_id":
                v = self._db.get(str(val))
                return [self._hand_out(v)] if v else []
            return [self._hand_out(client) for client in self._db.values()
                    if client.get(key) == val]

    def _hand_out(self, record: dict) -> Client:
        """Build a Client from a stored record and remember that record.

        ``add_item`` compares the two, to tell the fields the caller changed
        from the fields another instance changed after this lookup. The
        Client gets its own copy, so a caller that mutates it in place does
        not change the store.
        """
        client = cast2client(copy.deepcopy(record))
        self._handed_out[id(client)] = record
        weakref.finalize(client, self._handed_out.pop, id(client), None)
        return client

    def __len__(self) -> int:
        """
        Get the number of clients in the database.

        Returns:
            The number of clients in the database.
        """
        with self._lock:
            self._refresh_records()
            return len(self._db)

    def __iter__(self) -> Iterable['Client']:
        """
        Iterate over all clients in the JSON database.

        Every record goes out through ``_hand_out``, the same path
        ``search_by_value`` uses, so a caller that mutates what it got back
        and then calls ``update_item`` has its change written. The
        ``allow-msg`` CLI resolves its client by iterating.

        Returns:
            An iterator over the clients in the database.
        """
        with self._lock:
            self._refresh_records()
            records = list(self._db.values())
        for record in records:
            yield self._hand_out(record)

    @staticmethod
    def _merge_record(mine, baseline, disk_rec):
        """Fold ``mine`` into ``disk_rec`` per field.

        Fields this instance did not touch (equal to ``baseline``) come
        from ``disk_rec`` — another instance may have advanced them. Fields
        it did touch keep this instance's value.
        """
        if baseline is None:
            return copy.deepcopy(mine)
        merged = copy.deepcopy(disk_rec) if isinstance(disk_rec, dict) else {}
        for key, my_val in mine.items():
            if key not in baseline or baseline[key] != my_val:
                merged[key] = copy.deepcopy(my_val)
        return merged

    def commit(self) -> bool:
        """
        Commit changes to the JSON database.

        Each commit carries only the records this instance changed since
        its last commit, merged per field into the on-disk state re-read
        at commit time: a field this instance did not touch keeps the
        value another instance wrote. The whole-record overwrite that let
        one consumer erase another consumer's grant is gone.

        A missing on-disk record counts as no baseline: the full record
        this instance holds is written back, never a partial one.

        A commit with no pending changes writes nothing.

        The whole write holds the store lock, so no other consumer can
        commit between the re-read and the write.

        A store file that cannot be read is never overwritten: the commit
        fails, returns ``False`` and leaves the file as it is.

        A failed commit drops the pending changes, so memory never holds
        what the file does not. Make the change again to retry it.
        """
        with self._lock:
            return self._commit_locked()

    def _commit_locked(self) -> bool:
        """The body of ``commit``, with the in-memory records guarded."""
        updated, self._updated = self._updated, []
        try:
            baselines = {cid: self._baseline.get(cid) for cid in self._dirty}
            mine = {cid: dict(self._db[cid])
                    for cid in self._dirty if cid in self._db}
            self._dirty.clear()
            self._baseline.clear()
            if not mine:
                # nothing changed here: write nothing, a read-only close
                # must not erase a concurrent instance's newer records
                return True
            merged = {cid: self._merge_record(rec, baselines.get(cid), None)
                      for cid, rec in mine.items()}
            with self._db.lock:
                disk = self._read_store_locked()
                for cid, rec in merged.items():
                    if cid in disk:
                        merged[cid] = self._merge_record(
                            rec, baselines.get(cid), disk.get(cid))
                    else:
                        # a record no longer present in the store file
                        # has no baseline: write the full record this
                        # instance holds, never a partial merge
                        baseline_here = baselines.get(cid)
                        if baseline_here is not None:
                            full = copy.deepcopy(rec)
                            full.update({
                                k: v for k, v in
                                (baselines[cid] or {}).items()
                                if k not in full
                            })
                            merged[cid] = full
                disk.update(merged)
                self._db.clear()
                self._db.update(disk)
                # write under the same lock hold, atomic; the store lock is
                # not reentrant, store() cannot be called while it is held
                self._atomic_write_locked(self._serialize(disk))
                self._file_state = self._stat_store()
            return True
        except Exception as e:
            LOG.error(f"Failed to save {self._db.path} - {e}")
            self._file_state = ()  # memory differs from the file: read again
            for reference, record in reversed(updated):
                client = reference()
                if client is not None:
                    self._handed_out[id(client)] = record
            return False

    def _read_store_locked(self) -> dict:
        """Read the store file while the store lock is held.

        Returns the plain records. An encrypted store is decrypted here,
        so the merge sees the same shape the in-memory dict has. A missing
        or empty file holds no records.

        Raises:
            RuntimeError: the file has contents that are not a client store
                this instance can read. The message names the file.
        """
        path = self._db.path
        try:
            if not os.path.isfile(path) or not os.path.getsize(path):
                return {}
            with open(path, encoding="utf-8") as f:
                contents = f.read()
            try:
                records = json.loads(contents)
            except ValueError:
                # Only for a file that a person wrote with comments: it
                # breaks a value that holds U+2028, U+2029 or U+0085.
                records = load_commented_json(path)
            if self.password:
                records = json.loads(decrypt_from_json(self.password, records))
        except (LookupError, OSError, TypeError, ValueError) as e:
            raise RuntimeError(
                f"cannot read the client store {path}: {e!r}. The file was "
                f"not changed. Repair it, restore a backup, or move it away "
                f"to start with no clients.") from e
        if not isinstance(records, dict) or \
                not all(isinstance(r, dict) for r in records.values()):
            raise RuntimeError(
                f"cannot read the client store {path}: it does not hold "
                f"client records. If it is encrypted, set the password. "
                f"The file was not changed.")
        return records

    def _serialize(self, records: dict) -> str:
        """Serialize the records the same way the storage class does.

        An encrypted store stays encrypted: the payload is the AES-GCM
        envelope, never the plain records. ``EncryptedJsonStorage.store``
        cannot do this step here, because the store lock is held and is
        not reentrant.
        """
        if self.password:
            envelope = json.loads(encrypt_as_json(self.password, records))
            return json.dumps(envelope, indent=4, ensure_ascii=False)
        return json.dumps(records, indent=4, ensure_ascii=False)

    def _atomic_write_locked(self, payload: str) -> None:
        """Write the store file atomically while the store lock is held.

        The mode of an existing store file is preserved: ``mkstemp``
        creates the temporary file at 0600, and without this step
        ``os.replace`` would carry that mode onto a store an operator
        set group-readable on purpose.
        """
        path = os.path.realpath(self._db.path)
        try:
            old_mode = os.stat(path).st_mode & 0o7777
        except OSError:
            old_mode = None
        fd, tmp_path = mkstemp(dir=os.path.dirname(path) or ".",
                               prefix=".tmp_", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            if old_mode is not None:
                os.chmod(tmp_path, old_mode)
            os.replace(tmp_path, path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise
