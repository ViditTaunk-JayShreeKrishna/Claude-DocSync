"""Pure RepoData -> Markdown renderer (FR-5..FR-8, NFR-5). No I/O, no timestamps."""
import json
import re
import tomllib

from docsync.models import NOT_FOUND, RepoData

MAX_SECTION_CHARS = 20_000
MAX_DEPS_PER_FILE = 200
TRUNCATED = "[truncated]"

SETUP_KEYS = ("install", "setup", "getting started")
USAGE_KEYS = ("usage", "example")
TESTS_KEYS = ("test",)

_ATX = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
_ATX_EMPTY = re.compile(r"^ {0,3}#{1,6}[ \t]*$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


# ---------------------------------------------------------------- README

def _headings(lines: list[str]) -> list[tuple[int, int, str, int]]:
    """Return (line_index, level, text, body_start) for headings outside fenced code."""
    found: list[tuple[int, int, str, int]] = []
    fence = ""
    skip_next = False
    for i, line in enumerate(lines):
        if skip_next:
            skip_next = False
            continue
        fence_match = _FENCE.match(line)
        if fence:
            if fence_match and fence_match.group(1)[0] == fence[0] and len(fence_match.group(1)) >= len(fence):
                fence = ""
            continue
        if fence_match:
            fence = fence_match.group(1)
            continue
        atx = _ATX.match(line)
        if atx:
            found.append((i, len(atx.group(1)), atx.group(2).strip(), i + 1))
        elif line.strip() and not _ATX_EMPTY.match(line) and i + 1 < len(lines):
            setext = _SETEXT.match(lines[i + 1])
            if setext:
                level = 1 if setext.group(1)[0] == "=" else 2
                found.append((i, level, line.strip(), i + 2))
                skip_next = True
    return found


def _cap(text: str) -> str:
    if len(text) <= MAX_SECTION_CHARS:
        return text
    return text[:MAX_SECTION_CHARS].rstrip() + "\n" + TRUNCATED


def extract_section(readme: str, keywords: tuple[str, ...]) -> str:
    """Body of the first heading containing a keyword, or `Not Found`."""
    if not readme or readme == NOT_FOUND:
        return NOT_FOUND
    lines = readme.splitlines()
    heads = _headings(lines)
    for pos, (idx, level, text, start) in enumerate(heads):
        if not any(k in text.lower() for k in keywords):
            continue
        end = next((h[0] for h in heads[pos + 1:] if h[1] <= level), len(lines))
        body = "\n".join(lines[start:end]).strip()
        return _cap(body) if body else NOT_FOUND
    return NOT_FOUND


# ---------------------------------------------------------- dependencies

def _requirements_txt(text: str) -> set[str]:
    names = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-") or "://" in line:
            continue
        match = _NAME.match(line)
        if match:
            names.add(match.group(0))
    return names


def _pep508_names(items) -> set[str]:
    if not isinstance(items, list):
        return set()
    names = set()
    for item in items:
        match = _NAME.match(item.strip()) if isinstance(item, str) else None
        if match:
            names.add(match.group(0))
    return names


def _pyproject_toml(text: str) -> set[str]:
    data = tomllib.loads(text)
    project = data.get("project", {})
    names = _pep508_names(project.get("dependencies")) if isinstance(project, dict) else set()
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    if isinstance(poetry, dict):
        names |= {k for k in poetry if k.lower() != "python"}
    return names


def _package_json(text: str) -> set[str]:
    data = json.loads(text)
    if not isinstance(data, dict):
        return set()
    names: set[str] = set()
    for key in ("dependencies", "devDependencies"):
        section = data.get(key)
        if isinstance(section, dict):
            names |= set(section)
    return names


def _pom_xml(text: str) -> set[str]:
    blocks = re.findall(r"<dependency>(.*?)</dependency>", text, re.DOTALL)
    names = set()
    for block in blocks:
        match = re.search(r"<artifactId>\s*([^<\s]+)\s*</artifactId>", block)
        if match:
            names.add(match.group(1))
    return names


def _go_mod(text: str) -> set[str]:
    names = set()
    in_block = False
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if in_block:
            if line == ")":
                in_block = False
            elif line:
                names.add(line.split()[0])
        elif re.match(r"require\s*\($", line):
            in_block = True
        elif line.startswith("require ") and len(line.split()) >= 2:
            names.add(line.split()[1])
    return names


def _gemfile(text: str) -> set[str]:
    return set(re.findall(r"^\s*gem\s+['\"]([^'\"]+)['\"]", text, re.MULTILINE))


_PARSERS = {
    "requirements.txt": _requirements_txt,
    "pyproject.toml": _pyproject_toml,
    "package.json": _package_json,
    "pom.xml": _pom_xml,
    "go.mod": _go_mod,
    "Gemfile": _gemfile,
}


def _dependency_names(filename: str, text: str) -> list[str]:
    parser = _PARSERS.get(filename)
    if parser is None or not isinstance(text, str):
        return []
    try:
        names = parser(text)
    except (ValueError, AttributeError, TypeError):  # TOMLDecodeError, JSONDecodeError are ValueErrors
        return []
    return sorted(names)[:MAX_DEPS_PER_FILE]


def _dependencies_section(files: dict[str, str]) -> str:
    lines = []
    for filename in sorted(files):
        names = _dependency_names(filename, files[filename])
        if names:
            lines.append(f"- {filename}: " + ", ".join(names))
    return "\n".join(lines) if lines else NOT_FOUND


# ------------------------------------------------------------- rendering

def _text_or_not_found(value: str | None) -> str:
    return value.strip() if value and value.strip() else NOT_FOUND


def _license(value: str | None) -> str:
    text = _text_or_not_found(value)
    return NOT_FOUND if text.upper() == "NOASSERTION" else text


def _tech_stack(languages: tuple[str, ...]) -> str:
    names = [n for n in languages if n and n.strip()]
    return "\n".join(f"- {n}" for n in names) if names else NOT_FOUND


def render(data: RepoData) -> str:
    """Render the 8 fixed sections in order. Same input gives identical output."""
    sections = [
        ("Overview", _text_or_not_found(data.description)),
        ("Tech Stack", _tech_stack(data.languages)),
        ("Setup", extract_section(data.readme, SETUP_KEYS)),
        ("Usage", extract_section(data.readme, USAGE_KEYS)),
        ("Dependencies", _dependencies_section(data.dependency_files)),
        ("Tests", extract_section(data.readme, TESTS_KEYS)),
        ("License", _license(data.license)),
        ("Last Updated", _text_or_not_found(data.commit.date)),
    ]
    return "\n\n".join(f"## {title}\n\n{body}" for title, body in sections) + "\n"
