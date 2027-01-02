"""
How to use Melder, written for agents: the skill this package carries, readable without building anything.

Purpose:
    Publish `melder.__skills__`, the way into the folder `melder/.agents/skills`. It holds one skill, `melder`, in the
    open Agent Skills format: a first page, `SKILL.md`, and pages in folders by subsystem under `references/`, each read
    when it is needed. Tools that link the skills of installed packages into a project find the folder there, and it
    always matches the installed version.

Example:
    >>> import melder
    >>> print(melder.__skills__)                                     # doctest: +SKIP
    >>> text = melder.__skills__["melder"]
    >>> text = melder.__skills__["melder/references/start/rules.md"]  # doctest: +SKIP

System Context:
    A package-root surface beside the document surfaces (`__architecture__` and the rest). Importing it reads no page,
    and it takes part in no binding, resolution or cleanup path.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import List, Optional


class PackagedSkills:
    """
    The skills in one folder, read by name.

    Purpose:
        Give an agent the skill pages that ship inside the installed package, by name, and the folder for a tool that
        wants the files.

    Contract:
        - Iterating gives every name that can be read: each skill (a folder with a `SKILL.md`), followed by its other
          pages as paths relative to the skills folder, in sorted order.
        - `skills["melder"]` is that skill's first page; `skills["melder/references/start/rules.md"]` is another page.
          Any other name is a KeyError that lists the names there are, so nothing outside the folder can be read this
          way.
        - Printing it lists each skill with its description, then the names of its pages.
        - A page is read from disk each time it is asked for, as UTF-8.

    Threading:
        Holds only its folder, which never changes, so any thread may read it.

    Lifecycle:
        It holds a path and no resource, so it has nothing to clean up.

    AGENT_ACCESS: public
    AGENT_PURPOSE: Read the agent skills that ship with the installed Melder.
    """

    __slots__ = ("path",)

    def __init__(self, path: Path) -> None:
        """
        Keep the skills folder.

        Args:
            path: A folder with one directory for each skill, each with a `SKILL.md`.

        Returns:
            None.
        """
        self.path: Path = path

    def __iter__(self) -> Iterator[str]:
        """
        Give every name that can be read: each skill, followed by its other pages.

        Returns:
            Iterator[str]: The skill folders' names and the other pages' paths relative to `path`, with `/`.
        """
        for first in sorted(self.path.glob("*/SKILL.md")):
            skill = first.parent
            yield skill.name
            for page in sorted(skill.rglob("*.md")):
                if page != first:
                    yield page.relative_to(self.path).as_posix()

    def __getitem__(self, name: str) -> str:
        """
        Read a skill's first page, or one of its other pages.

        Args:
            name: One of the names that iterating this object gives.

        Returns:
            str: The page, in Markdown.

        Raises:
            KeyError: There is no such page; the message lists the names there are.
        """
        names = list(self)
        if name not in names:
            raise KeyError(f"There is no page {name!r}. There are: {', '.join(names)}.")
        page = self.path / name
        return (page / "SKILL.md" if page.is_dir() else page).read_text(encoding="utf-8")

    def __repr__(self) -> str:
        """
        List each skill with its description, then its other pages, one name to a line.

        Returns:
            str: The listing.
        """
        lines: List[str] = []
        for name in self:
            if "/" in name:
                lines.append(f"  {name}")
                continue
            description = self._description(self[name])
            lines.append(name if description is None else f"{name}: {description}")
        return "\n".join(lines)

    @staticmethod
    def _description(page: str) -> Optional[str]:
        """
        Find the `description:` line of a skill's first page.

        Args:
            page: The text of a `SKILL.md`.

        Returns:
            Optional[str]: The text after `description:`, or None when the page has no such line.
        """
        for line in page.splitlines():
            if line.startswith("description: "):
                return line[len("description: "):]
        return None


__skills__ = PackagedSkills(Path(__file__).parent / ".agents" / "skills")
