"""
How to use Melder, written for agents: where the skill this package carries is, and the page that starts there.

Purpose:
    Publish `melder.__skills__`, the way into the folder `melder/.agents/skills`. It holds one skill, `melder`, in the
    open Agent Skills format: a first page, `SKILL.md`, and pages in folders by subsystem under `references/`, each read
    when it is needed. Beside the folder, `melder/.agents/AGENTS.md` says what Melder is and where to start. Tools that
    link the skills of installed packages into a project find the folder there, and it always matches the installed
    version.

Example:
    >>> import melder
    >>> print(melder.__skills__)                                      # doctest: +SKIP
    >>> page = melder.__skills__.path / "melder" / "SKILL.md"
    >>> text = page.read_text(encoding="utf-8")

System Context:
    A package-root surface beside the document surfaces (`__architecture__` and the rest). Importing it reads no page,
    and it takes part in no binding, resolution or cleanup path.
"""

from pathlib import Path


class PackagedSkills:
    """
    Where the skills that ship with the package are, and how to start reading them.

    Purpose:
        Send an agent with only the installed package to the skill pages: printing this shows the package's
        `AGENTS.md` and the skills folder, and `path` reads any page.

    Contract:
        - `path` is the skills folder: one folder for each skill, each with a `SKILL.md`.
        - Printing it shows the `AGENTS.md` beside the folder, then `Skills folder: <path>`.
        - A page is an ordinary file under `path`.
        - `AGENTS.md` is read from disk each time it is printed, as UTF-8.

    Threading:
        Holds only its folder, which never changes, so any thread may read it.

    Lifecycle:
        It holds a path and no resource, so it has nothing to clean up.

    AGENT_ACCESS: public
    AGENT_PURPOSE: Start reading the agent skill that ships with the installed Melder.
    """

    __slots__ = ("path",)

    def __init__(self, path: Path) -> None:
        """
        Keep the skills folder.

        Args:
            path: A folder with one directory for each skill, with an `AGENTS.md` beside it.

        Returns:
            None.
        """
        self.path: Path = path

    def __repr__(self) -> str:
        """
        Show how to start: the guide beside the folder, then where the folder is.

        Returns:
            str: The text of `AGENTS.md`, then `Skills folder: <path>`.

        Raises:
            FileNotFoundError: The install has no `AGENTS.md` beside the folder.
        """
        guide = (self.path.parent / "AGENTS.md").read_text(encoding="utf-8")
        return f"{guide.rstrip()}\n\nSkills folder: {self.path}"


__skills__ = PackagedSkills(Path(__file__).parent / ".agents" / "skills")
