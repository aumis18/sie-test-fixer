import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("Workflow:", "Input:", "Action:", "Proof:")


def test_readme_opens_with_the_four_required_lines():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 4
    for index, prefix in enumerate(REQUIRED):
        assert lines[index].startswith(prefix), lines[index]


def test_republish_sentence_is_present():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Superlinked has permission to republish this project as an example." in text
    assert "MIT" in (ROOT / "LICENSE").read_text(encoding="utf-8")


def test_repo_has_no_obvious_secrets():
    pattern = re.compile(r"(sk-[A-Za-z0-9_\-]{12,}|SIE_API_KEY\s*=\s*\S+|XAVA_API_KEY\s*=\s*\S+)")
    offenders = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".venv", ".git", "__pycache__", ".sie"} for part in path.parts):
            continue
        if path.suffix in {".pyc", ".png", ".whl"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if pattern.search(text):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
