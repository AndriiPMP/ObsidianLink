import os

from script.others import files_process


def test_get_file_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("TARGET_DIR", str(tmp_path))
    (tmp_path / "subdir").mkdir()
    files = [tmp_path / "file1.md", tmp_path / "subdir" / "file2.md"]
    for path in files:
        path.touch()

    assert set(files_process.get_file_paths()) == {str(path) for path in files}


def test_format_paths(tmp_path):
    relative = ["file1.md", os.path.join("subdir", "file2.md")]
    paths = [tmp_path / name for name in relative]
    assert files_process.format_paths(paths, tmp_path) == relative


def test_get_files_content(tmp_path):
    paths = [tmp_path / "file1.md", tmp_path / "file2.md"]
    contents = ["content 1", "content 2"]
    for path, text in zip(paths, contents):
        path.write_text(text, encoding="utf-8")

    assert files_process.get_files_content(paths) == contents


def test_get_files_data_keeps_content_with_its_path(tmp_path, monkeypatch):
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    binary = tmp_path / "image.png"
    binary.write_bytes(bytes([255]))
    note = tmp_path / "note.md"
    note.write_text("note content", encoding="utf-8")
    monkeypatch.setattr(files_process, "get_file_paths", lambda: [str(binary), str(note)])

    assert files_process.get_files_data() == [
        {"path": str(note), "formated_path": "note.md", "content": "note content"}
    ]
