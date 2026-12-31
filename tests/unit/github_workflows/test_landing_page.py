"""Keep the static landing page in pages/ honest: its program, its files and what a visitor's browser may load."""

from html.parser import HTMLParser
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[3]
PAGES = ROOT / "pages"


class LandingPage(HTMLParser):
    """Collect the first program's text, every id and every address the page names."""

    def __init__(self) -> None:
        super().__init__()
        self.program = ""
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.loaded: list[str] = []
        self._in_program = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "pre" and values.get("id") == "hello":
            self._in_program = True
        if tag == "a":
            self.links.append(values["href"])
        elif tag == "link" and values["rel"] != "canonical":
            self.loaded.append(values["href"])
        elif "src" in values:
            self.loaded.append(values["src"])
        self.loaded.extend(entry.split()[0] for entry in values.get("srcset", "").split(",") if entry.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag == "pre":
            self._in_program = False

    def handle_data(self, data: str) -> None:
        if self._in_program:
            self.program += data


def landing_page() -> LandingPage:
    page = LandingPage()
    page.feed((PAGES / "index.html").read_text(encoding="utf-8"))
    return page


def test_the_page_shows_the_readme_program_unchanged() -> None:
    """The README's first program is the tested wording; the page's highlighted copy must not drift from it."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    match = re.search(r"```python\n(.*?)```", readme, re.DOTALL)
    assert match is not None
    assert landing_page().program.strip() == match.group(1).strip()


def test_the_page_loads_only_files_it_ships() -> None:
    """No tracker, CDN or remote font: everything a visit loads is a file in pages/, and every anchor exists."""
    page = landing_page()
    css = (PAGES / "site.css").read_text(encoding="utf-8")
    loaded = page.loaded + re.findall(r"url\(([^)]+)\)", css)
    assert loaded
    for name in loaded:
        assert "//" not in name and (PAGES / name).is_file(), name
    assert "@import" not in css
    assert {link[1:] for link in page.links if link.startswith("#")} <= page.ids


def test_documentation_links_name_pages_that_exist() -> None:
    """Every link into the hosted documentation has its source page in docs/, or is one the documentation build generates."""
    base = "https://melder.readthedocs.io/en/latest/"
    names = [link.removeprefix(base) for link in landing_page().links if link.startswith(base)]
    generated = {"", "contents.html", "reference/architecture.html"}
    assert set(names) - generated
    for name in set(names) - generated:
        source = ROOT / "docs" / name.removesuffix(".html")
        assert any(source.with_suffix(suffix).is_file() for suffix in (".md", ".rst")), name
