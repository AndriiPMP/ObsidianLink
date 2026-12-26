from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from script.others import set_base_dir as base_dir_mod
from script.storage import index_note, link_note, vector_store


def test_init_upsert_and_count(tmp_path):
    db_path = tmp_path / "data" / "vectors.db"
    created = vector_store.init_db(db_path)
    assert created == db_path
    assert db_path.is_file()
    assert vector_store.count_documents(db_path) == 0

    vector_store.add_document(
        formated_path="IT/note.md",
        full_path=str(tmp_path / "IT" / "note.md"),
        content="first version",
        vector=[3.0, 4.0],
        db_path=db_path,
    )
    assert vector_store.count_documents(db_path) == 1

    emb = vector_store.get_embedding("IT/note.md", db_path=db_path)
    assert emb is not None
    assert np.allclose(emb, np.array([0.6, 0.8], dtype=np.float32), atol=1e-6)

    # Upsert replaces existing entry without increasing row count
    vector_store.add_document(
        formated_path="IT/note.md",
        full_path=str(tmp_path / "IT" / "note.md"),
        content="second version",
        vector=[1.0, 0.0],
        db_path=db_path,
    )
    assert vector_store.count_documents(db_path) == 1
    emb2 = vector_store.get_embedding("IT/note.md", db_path=db_path)
    assert emb2 is not None
    assert np.allclose(emb2, np.array([1.0, 0.0], dtype=np.float32), atol=1e-6)


def test_cosine_search_ranking_threshold_and_limit(tmp_path):
    db_path = tmp_path / "vectors.db"
    vector_store.add_document("a.md", str(tmp_path / "a.md"), "a", [1.0, 0.0, 0.0], db_path)
    vector_store.add_document("b.md", str(tmp_path / "b.md"), "b", [0.9, 0.43589, 0.0], db_path)
    vector_store.add_document("c.md", str(tmp_path / "c.md"), "c", [0.0, 1.0, 0.0], db_path)
    vector_store.add_document("wrong_dim.md", str(tmp_path / "wrong_dim.md"), "d", [1.0, 0.0], db_path)

    results = vector_store.search_similar(
        query_vector=[2.0, 0.0, 0.0],
        limit=4,
        min_score=0.775,
        db_path=db_path,
    )
    assert [r["formated_path"] for r in results] == ["a.md", "b.md"]
    assert results[0]["score"] == pytest.approx(1.0, abs=1e-5)
    assert results[1]["score"] == pytest.approx(0.9, abs=1e-4)

    # Zero vector produces no matches instead of NaN
    assert vector_store.search_similar([0.0, 0.0, 0.0], db_path=db_path) == []


def test_search_skips_and_prunes_moved_files(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    alive = vault / "alive.md"
    alive.write_text("alive note", encoding="utf-8")
    db_path = tmp_path / "vectors.db"

    vector_store.add_document("alive.md", str(alive), "alive", [1.0, 0.0], db_path)
    vector_store.add_document("moved_away.md", str(vault / "moved_away.md"), "stale", [1.0, 0.0], db_path)
    assert vector_store.count_documents(db_path) == 2

    results = vector_store.search_similar(
        query_vector=[1.0, 0.0],
        limit=4,
        min_score=0.775,
        db_path=db_path,
        base_dir=vault,
        prune_missing=True,
    )
    assert [r["formated_path"] for r in results] == ["alive.md"]
    assert vector_store.count_documents(db_path) == 1


def test_process_link_reuses_stored_embedding_and_avoids_duplicate_links(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    notes = vault / "IT"
    notes.mkdir(parents=True)
    a = notes / "a.md"
    b = notes / "b.md"
    a.write_text("alpha", encoding="utf-8")
    b.write_text("beta", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))

    embed_calls = 0

    def fake_embed(text: str):
        nonlocal embed_calls
        embed_calls += 1
        return [1.0, 0.0]

    monkeypatch.setattr(index_note, "generate_embedding", fake_embed)
    monkeypatch.setattr(link_note, "generate_embedding", fake_embed)

    task_a = {"path": str(a), "formated_path": os.path.join("IT", "a.md"), "content": "alpha"}
    task_b = {"path": str(b), "formated_path": os.path.join("IT", "b.md"), "content": "beta"}

    index_note.process_and_add_doc(task_a)
    index_note.process_and_add_doc(task_b)
    assert embed_calls == 2

    # Linking reuses stored embeddings (no extra embedding API calls)
    link_note.process_link(task_a)
    assert embed_calls == 2
    assert a.read_text(encoding="utf-8").strip() == "alpha\n\n - [[IT/b]]"

    # Running again does not duplicate the link
    link_note.process_link(task_a)
    assert a.read_text(encoding="utf-8").count("[[IT/b]]") == 1


def test_set_base_dir_validates_and_writes_env(tmp_path, monkeypatch):
    vault = tmp_path / "План"
    vault.mkdir()
    note = vault / "n.md"
    note.write_text("x", encoding="utf-8")
    env_file = tmp_path / ".env"
    env_file.write_text("BASE_DIR=Add you base dir\n", encoding="utf-8")
    monkeypatch.delenv("BASE_DIR", raising=False)

    assert base_dir_mod.validate_base_dir("")[0] is False
    assert base_dir_mod.validate_base_dir(str(note))[0] is False

    saved = base_dir_mod.set_base_dir(f'"{vault}"', env_path=env_file)
    assert saved == str(vault.resolve())
    assert os.environ["BASE_DIR"] == saved
    assert Path(env_file).read_text(encoding="utf-8").strip().startswith("BASE_DIR=")
