import sqlite3
from pathlib import Path


def test_cleanup_only_removes_legacy_tables_and_can_be_repeated(tmp_path):
    script = (Path(__file__).resolve().parents[2] / "docs/operations/remove-legacy-voice-tables.sql").read_text(encoding="utf-8")
    with sqlite3.connect(tmp_path / "test.db") as db:
        db.executescript("CREATE TABLE students (id TEXT); INSERT INTO students VALUES ('kept');"
                         "CREATE TABLE learner_preferences (accent TEXT); INSERT INTO learner_preferences VALUES ('en-US');"
                         "CREATE TABLE voice_samples (data BLOB); INSERT INTO voice_samples VALUES (X'00');")
        db.executescript(script)
        db.executescript(script)
        assert db.execute("SELECT id FROM students").fetchall() == [("kept",)]
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "learner_preferences" not in tables
        assert "voice_samples" not in tables
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
