import subprocess
from pathlib import Path

from app.core.config import Settings
from app.core.errors import EvalFailure
from scripts.abo_settings import load_settings
from scripts.import_abo import BACKEND_DIR, ENV_ROOT, env_file_for

EVAL_DIR = BACKEND_DIR / "eval"
QUERIES_PATH = EVAL_DIR / "queries.jsonl"
RESULTS_PATH = EVAL_DIR / "results.md"
DATA_DIR = BACKEND_DIR.parents[1] / "cerlume-data"
GRADES_PATH = DATA_DIR / "eval-grades.json"
ABO_CACHE_DIR = DATA_DIR / "abo"
RUNS_DIR = DATA_DIR / "eval-runs"
TARGET = "local"
COMMIT_COMMAND = ("git", "rev-parse", "--short", "HEAD")
DIRTY_COMMAND = (
    "git",
    "status",
    "--porcelain",
    "--",
    ".",
    ":(exclude)eval/queries.jsonl",
    ":(exclude)eval/results.md",
    ":(exclude)eval/assistant_results.md",
)
DIRTY_SUFFIX = "-dirty"


def load_local_settings() -> Settings:
    return load_settings(env_file_for(TARGET, ENV_ROOT))


def run_git(command: tuple[str, ...], repo_dir: Path) -> str:
    done = subprocess.run(command, cwd=repo_dir, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise EvalFailure(f"git failed: {' '.join(command)}")
    return done.stdout.strip()


def commit_hash(repo_dir: Path = BACKEND_DIR) -> str:
    short = run_git(COMMIT_COMMAND, repo_dir)
    if not short:
        raise EvalFailure("could not read the git commit hash")
    return short + DIRTY_SUFFIX if run_git(DIRTY_COMMAND, repo_dir) else short
