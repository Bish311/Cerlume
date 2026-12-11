import logging
import re
import subprocess
import sys

MAX_SUBJECT = 72
SUBJECT_PATTERN = re.compile(
    r"^(feat|fix|refactor|chore|docs|test|ci|perf)(\([a-z0-9-]+\))?: \S.*$"
)
BANNED_SUBJECTS = {"wip", "fixes", "update stuff", "done for today", "final changes"}
BANNED_TRAILERS = re.compile(r"co-authored-by|generated with", re.IGNORECASE)
SEPARATOR = "\x00"

logger = logging.getLogger("check_commits")


def check_message(message: str) -> list[str]:
    found: list[str] = []
    subject = message.split("\n", 1)[0].strip()
    description = subject.split(": ", 1)[-1].lower()
    if not SUBJECT_PATTERN.match(subject):
        found.append(f"subject is not a conventional commit: {subject}")
    if len(subject) > MAX_SUBJECT:
        found.append(f"subject is {len(subject)} chars, limit is {MAX_SUBJECT}: {subject}")
    if subject.lower() in BANNED_SUBJECTS or description in BANNED_SUBJECTS:
        found.append(f"vague subject: {subject}")
    if BANNED_TRAILERS.search(message):
        found.append(f"banned phrase in message: {subject}")
    return found


def read_messages(git_range: str) -> list[str]:
    result = subprocess.run(
        ["git", "log", "--no-merges", "--format=%B%x00", git_range],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    messages: list[str] = []
    for chunk in result.stdout.split(SEPARATOR):
        if chunk.strip():
            messages.append(chunk.strip())
    return messages


def main(args: list[str]) -> int:
    found: list[str] = []
    for message in read_messages(args[0]):
        found.extend(check_message(message))
    for violation in found:
        logger.error(violation)
    return 1 if found else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main(sys.argv[1:]))
