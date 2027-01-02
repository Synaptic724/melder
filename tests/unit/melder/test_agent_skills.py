"""
The agent skill that ships with the package: `md.__skills__`, its pages, and that the build takes all of them.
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
    A skills folder with two skills, one of them with pages in two subsystem folders.

    Args:
        tmp_path: Pytest's scratch folder.

    Returns:
        Path: The folder.
    """
    first = tmp_path / "alpha"
    (first / "references" / "start").mkdir(parents=True)
    (first / "references" / "sharing").mkdir(parents=True)
    (first / "SKILL.md").write_text("---\nname: alpha\ndescription: The first one.\n---\n# Alpha\n", encoding="utf-8")
    (first / "references" / "start" / "rules.md").write_text("# Rules\n", encoding="utf-8")
    (first / "references" / "sharing" / "linking.md").write_text("# Linking ü\n", encoding="utf-8")
    second = tmp_path / "beta"
    second.mkdir()
    (second / "SKILL.md").write_text("# Beta, without a description\n", encoding="utf-8")
    (tmp_path / "not-a-skill").mkdir()
    (tmp_path / "not-a-skill" / "notes.md").write_text("# Notes\n", encoding="utf-8")
    return tmp_path


def test_iterating_gives_each_skill_followed_by_its_pages(folder: Path) -> None:
    """Skills come in name order, each followed by its other pages; a folder without SKILL.md isn't a skill."""
    assert list(PackagedSkills(folder)) == [
        "alpha",
        "alpha/references/sharing/linking.md",
        "alpha/references/start/rules.md",
        "beta",
    ]


def test_a_skill_and_a_page_are_read_by_name(folder: Path) -> None:
    """A skill's name reads its SKILL.md; a page's name reads that page, as UTF-8."""
    skills = PackagedSkills(folder)

    assert skills["alpha"].endswith("# Alpha\n")
    assert skills["alpha/references/sharing/linking.md"] == "# Linking ü\n"


@pytest.mark.parametrize("name", ["gamma", "alpha/SKILL.md", "not-a-skill", "../alpha", "alpha/references"])
def test_any_other_name_is_a_key_error_that_lists_the_names(folder: Path, name: str) -> None:
    """Nothing but the listed names can be read, and the error says what there is."""
    skills = PackagedSkills(folder)

    with pytest.raises(KeyError, match="alpha/references/start/rules.md"):
        skills[name]


def test_printing_lists_each_skill_with_its_description_and_its_pages(folder: Path) -> None:
    """The listing shows a skill's description when it has one, and its pages indented under it."""
    assert repr(PackagedSkills(folder)) == (
        "alpha: The first one.\n"
        "  alpha/references/sharing/linking.md\n"
        "  alpha/references/start/rules.md\n"
        "beta"
    )


def test_a_folder_with_no_skill_lists_nothing(tmp_path: Path) -> None:
    """An empty folder has no names, and reading one says so."""
    skills = PackagedSkills(tmp_path)

    assert list(skills) == []
    with pytest.raises(KeyError, match="There are: ."):
        skills["melder"]


def test_melder_carries_its_skill() -> None:
    """The package's own skill is there, named, described and readable through `md.__skills__`."""
    assert "melder" in list(md.__skills__)
    assert md.__skills__["melder"].startswith("---\nname: melder\n")
    assert md.__skills__.path.is_dir()
    assert repr(md.__skills__).startswith("melder: Use the Melder Python package")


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
    for name in md.__skills__:
        page = md.__skills__.path / name
        file = page / "SKILL.md" if page.is_dir() else page
        broken += [f"{name}: {link}" for link in _links(md.__skills__[name]) if not (file.parent / link).is_file()]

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
