"""
The agent skill that ships with the package: `md.__skills__`, the pages, and that the build takes all of them.
"""

import re
import tomllib
from pathlib import Path, PurePosixPath
from typing import List

import pytest

import melder as md
from melder.__skills__ import PackagedSkills

REPOSITORY = Path(__file__).resolve().parents[3]


@pytest.fixture()
def folder(tmp_path: Path) -> Path:
    """
    A skills folder with one skill, and an `AGENTS.md` beside it, as the package has them.

    Args:
        tmp_path: Pytest's scratch folder.

    Returns:
        Path: The skills folder.
    """
    (tmp_path / "AGENTS.md").write_text("# Guide ü\nStart in skills/alpha.\n\n", encoding="utf-8")
    skill = tmp_path / "skills" / "alpha"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Alpha\n", encoding="utf-8")
    return tmp_path / "skills"


def test_printing_shows_the_guide_and_then_the_folder(folder: Path) -> None:
    """Printing gives the AGENTS.md beside the folder, without its trailing blank lines, then the folder."""
    assert str(PackagedSkills(folder)) == f"# Guide ü\nStart in skills/alpha.\n\nSkills folder: {folder}"


def test_the_path_is_the_folder(folder: Path) -> None:
    """The folder is kept as given, so a page reads from it."""
    skills = PackagedSkills(folder)

    assert skills.path == folder
    assert (skills.path / "alpha" / "SKILL.md").read_text(encoding="utf-8") == "# Alpha\n"


def test_a_missing_guide_is_an_error(tmp_path: Path) -> None:
    """A folder with no AGENTS.md beside it can be made, and says what is missing when printed."""
    skills = PackagedSkills(tmp_path / "skills")

    with pytest.raises(FileNotFoundError, match="AGENTS.md"):
        repr(skills)


def test_melder_carries_its_guide_and_skill() -> None:
    """`md.__skills__` prints the package's AGENTS.md with its folder, and the skill is in the folder."""
    first = md.__skills__.path / "melder" / "SKILL.md"

    assert first.read_text(encoding="utf-8").startswith("---\nname: melder\n")
    assert str(md.__skills__).startswith("# Melder for agents\n")
    assert "skills/melder/SKILL.md" in str(md.__skills__)
    assert str(md.__skills__).endswith(f"Skills folder: {md.__skills__.path}")


def _links(page: str) -> List[str]:
    """
    Find the relative Markdown links of a page.

    Args:
        page: The page's text.

    Returns:
        List[str]: The link targets that are relative paths, without a fragment.
    """
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    return [target.split("#")[0] for target in targets if "://" not in target and not target.startswith("#")]


def test_every_relative_link_in_a_page_points_at_a_file() -> None:
    """A page never sends a reader to a page that isn't there."""
    broken = []
    for file in sorted(md.__skills__.path.parent.rglob("*.md")):
        links = _links(file.read_text(encoding="utf-8"))
        broken += [f"{file.name}: {link}" for link in links if not (file.parent / link).is_file()]

    assert broken == []


def test_the_build_takes_every_file_of_the_skills() -> None:
    """Each file under `.agents` matches a package-data pattern, so the wheel and the sdist carry it."""
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = project["tool"]["setuptools"]["package-data"]["melder"]
    package = REPOSITORY / "src" / "melder"
    files = [path.relative_to(package).as_posix() for path in (package / ".agents").rglob("*") if path.is_file()]
    missed = [name for name in files if not any(PurePosixPath(name).full_match(pattern) for pattern in patterns)]

    assert files
    assert missed == []
