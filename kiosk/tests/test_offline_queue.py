import os
import stat
import time

from app.storage.offline_queue import OfflineQueue


def test_put_iterate_remove_roundtrip(tmp_path):
    queue = OfflineQueue(tmp_path / "q")
    assert queue.put("a", "check_in", [b"1", b"2", b"3"])
    assert queue.put("b", "check_out", [b"4"])
    assert queue.count() == 2

    events = list(queue.iter_events())
    assert [e.event_id for e in events] == ["a", "b"]  # oldest first
    assert events[0].frames == [b"1", b"2", b"3"]
    assert events[1].action == "check_out"

    queue.remove("a")
    assert [e.event_id for e in queue.iter_events()] == ["b"]


def test_queue_refuses_when_full(tmp_path):
    queue = OfflineQueue(tmp_path / "q", max_events=1)
    assert queue.put("a", None, [b"x"])
    assert not queue.put("b", None, [b"x"])
    assert queue.count() == 1


def test_files_are_private(tmp_path):
    queue = OfflineQueue(tmp_path / "q")
    queue.put("a", None, [b"x"])
    assert stat.S_IMODE(os.stat(queue.directory).st_mode) == 0o700
    (path,) = queue.directory.glob("*.json")
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_expired_events_are_purged(tmp_path, monkeypatch):
    queue = OfflineQueue(tmp_path / "q", ttl_seconds=60)
    queue.put("old", None, [b"x"])
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 120)
    assert queue.purge_expired() == 1
    assert queue.count() == 0


def test_corrupt_event_is_discarded(tmp_path):
    queue = OfflineQueue(tmp_path / "q")
    (queue.directory / "00000000000000000001_bad.json").write_text("{not json")
    assert list(queue.iter_events()) == []
    assert queue.count() == 0
