import subprocess
from pathlib import Path

from eval.cli import commit_hash

GIT = (
    "git",
    "-c",
    "user.name=Bish1",
    "-c",
    "user.email=bish1@example.com",
    "-c",
    "commit.gpgsign=false",
)
DIRTY_SUFFIX = "-dirty"


def git(repo: Path, *arguments: str) -> None:
    subprocess.run([*GIT, *arguments], cwd=repo, check=True, capture_output=True)


def make_repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    (tmp_path / "eval").mkdir()
    (tmp_path / "code.py").write_text("one\n", encoding="utf-8")
    (tmp_path / "eval" / "queries.jsonl").write_text("{}\n", encoding="utf-8")
    (tmp_path / "eval" / "results.md").write_text("header\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "chore: seed")
    return tmp_path


def test_clean_tree_gives_a_plain_short_hash(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    assert not commit_hash(repo).endswith(DIRTY_SUFFIX)


def test_changed_code_marks_the_commit_dirty(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "code.py").write_text("two\n", encoding="utf-8")
    assert commit_hash(repo).endswith(DIRTY_SUFFIX)


def test_untracked_code_marks_the_commit_dirty(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "extra.py").write_text("x\n", encoding="utf-8")
    assert commit_hash(repo).endswith(DIRTY_SUFFIX)


def test_eval_data_files_do_not_dirty_the_commit(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "eval" / "queries.jsonl").write_text("{}\n{}\n", encoding="utf-8")
    (repo / "eval" / "results.md").write_text("header\nrow\n", encoding="utf-8")
    (repo / "eval" / "assistant_results.md").write_text("row\n", encoding="utf-8")
    assert not commit_hash(repo).endswith(DIRTY_SUFFIX)
