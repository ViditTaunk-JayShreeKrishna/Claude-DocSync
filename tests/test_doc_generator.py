import json

from docsync.models import Commit, RepoData
from docsync.services import doc_generator as dg
from docsync.services.doc_generator import extract_section, render

SECTIONS = ["Overview", "Tech Stack", "Setup", "Usage", "Dependencies", "Tests", "License", "Last Updated"]


def section(md, title):
    parts = md.split(f"## {title}\n\n", 1)[1]
    return parts.split("\n\n## ", 1)[0].strip()


def test_empty_data_all_not_found():
    md = render(RepoData(owner="o", repo="r"))
    assert [l[3:] for l in md.splitlines() if l.startswith("## ")] == SECTIONS
    for title in SECTIONS:
        assert section(md, title) == "Not Found"


def test_full_render():
    data = RepoData(
        owner="o", repo="r", description="A demo", languages=("Python", "Shell"),
        license="MIT", commit=Commit(sha="abc", message="m", date="2024-01-02T03:04:05Z"),
        readme="# Demo\n\n## Install\n\npip install demo\n\n## Usage\n\nrun it\n\n## Testing\n\npytest\n",
        dependency_files={"requirements.txt": "requests>=2\n"},
    )
    md = render(data)
    assert section(md, "Overview") == "A demo"
    assert section(md, "Tech Stack") == "- Python\n- Shell"
    assert section(md, "Setup") == "pip install demo"
    assert section(md, "Usage") == "run it"
    assert section(md, "Tests") == "pytest"
    assert section(md, "Dependencies") == "- requirements.txt: requests"
    assert section(md, "License") == "MIT"
    assert section(md, "Last Updated") == "2024-01-02T03:04:05Z"


def test_noassertion_and_blank_values():
    md = render(RepoData(owner="o", repo="r", license="NOASSERTION", description="  "))
    assert section(md, "License") == "Not Found"
    assert section(md, "Overview") == "Not Found"
    assert dg._license(None) == "Not Found"


def test_determinism_bytes():
    data = RepoData(owner="o", repo="r", languages=("A", "B"), readme="## Usage\nx",
                    dependency_files={"go.mod": "require a/b v1", "Gemfile": "gem 'z'\ngem 'a'"})
    assert render(data).encode("utf-8") == render(data).encode("utf-8")


def test_no_match_and_none_readme():
    assert extract_section("# Title\n\ntext", dg.SETUP_KEYS) == "Not Found"
    assert extract_section("Not Found", dg.SETUP_KEYS) == "Not Found"
    assert extract_section("", dg.SETUP_KEYS) == "Not Found"


def test_first_match_wins():
    readme = "## Usage\n\nfirst\n\n## Examples\n\nsecond\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "first"


def test_case_insensitive_and_getting_started():
    assert extract_section("## GETTING STARTED\n\ngo\n", dg.SETUP_KEYS) == "go"


def test_nested_subheadings_kept_and_ends_at_same_level():
    readme = "## Usage\n\nintro\n\n### Detail\n\nmore\n\n## Other\n\nno\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "intro\n\n### Detail\n\nmore"


def test_ends_at_higher_level():
    readme = "## Usage\n\nbody\n\n# Top\n\nno\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "body"


def test_headings_inside_fences_ignored():
    readme = "## Install\n\n```sh\n# Usage comment\n## Setup\n```\n\nafter\n\n~~~\n# x\n~~~\n"
    out = extract_section(readme, dg.SETUP_KEYS)
    assert "# Usage comment" in out and out.endswith("~~~") and "after" in out
    assert extract_section("```\n## Usage\nhidden\n```\n", dg.USAGE_KEYS) == "Not Found"


def test_fence_not_closed_by_other_char():
    readme = "```\n~~~\n## Usage\nx\n```\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "Not Found"


def test_setext_headings():
    readme = "Intro\n=====\n\nUsage\n-----\n\nrun\n\nOther\n-----\n\nno\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "run"
    assert extract_section("Setup\n=====\n\nbody\n\nNext\n=====\n", dg.SETUP_KEYS) == "body"


def test_setext_ends_atx_section():
    readme = "## Usage\n\nrun\n\nOther\n-----\n\nno\n"
    assert extract_section(readme, dg.USAGE_KEYS) == "run"


def test_empty_section_not_found():
    assert extract_section("## Usage\n\n## Next\n\nx\n", dg.USAGE_KEYS) == "Not Found"
    assert extract_section("## Usage\n", dg.USAGE_KEYS) == "Not Found"
    assert extract_section("##\n\n## Usage\nx", dg.USAGE_KEYS) == "x"


def test_closing_hashes_stripped_from_heading():
    assert extract_section("## Usage ##\n\nx\n", dg.USAGE_KEYS) == "x"


def test_truncation_cap():
    out = extract_section("## Usage\n\n" + "a" * 25_000, dg.USAGE_KEYS)
    assert out == "a" * 20_000 + "\n[truncated]"
    exact = extract_section("## Usage\n\n" + "a" * 20_000, dg.USAGE_KEYS)
    assert exact == "a" * 20_000


def deps(name, text):
    return dg._dependency_names(name, text)


def test_requirements_txt():
    text = "# c\nrequests>=2  # x\n-r other.txt\n\nPyYAML==6\nrequests\ngit+https://x/y.git\n"
    assert deps("requirements.txt", text) == ["PyYAML", "requests"]


def test_pyproject():
    text = ('[project]\ndependencies = ["requests>=2", "markdown"]\n'
            '[tool.poetry.dependencies]\npython = "^3.11"\nflask = "1"\n')
    assert deps("pyproject.toml", text) == ["flask", "markdown", "requests"]


def test_pyproject_odd_types_and_failure():
    assert deps("pyproject.toml", '[project]\ndependencies = "x"\n') == []
    assert deps("pyproject.toml", '[project]\ndependencies = [1, "a"]\n') == ["a"]
    assert deps("pyproject.toml", "not = = toml") == []
    assert deps("pyproject.toml", "project = 3\n") == []


def test_package_json():
    text = json.dumps({"dependencies": {"b": "1", "a": "1"}, "devDependencies": {"c": "1"}})
    assert deps("package.json", text) == ["a", "b", "c"]
    assert deps("package.json", "[1]") == []
    assert deps("package.json", "{bad") == []
    assert deps("package.json", '{"dependencies": []}') == []


def test_pom_xml():
    text = ("<project><artifactId>self</artifactId><dependencies>"
            "<dependency><groupId>g</groupId><artifactId>junit</artifactId></dependency>"
            "<dependency><artifactId> guava </artifactId></dependency>"
            "<dependency><groupId>x</groupId></dependency></dependencies></project>")
    assert deps("pom.xml", text) == ["guava", "junit"]


def test_go_mod():
    text = ("module m\n\nrequire a/one v1.0.0\nrequire (\n\tb/two v1 // indirect\n\n\tc/three v2\n)\n")
    assert deps("go.mod", text) == ["a/one", "b/two", "c/three"]


def test_gemfile():
    text = "source 'https://rubygems.org'\ngem 'rails', '~> 7'\n  gem \"rspec\"\n"
    assert deps("Gemfile", text) == ["rails", "rspec"]


def test_unknown_file_and_non_string():
    assert deps("other.txt", "x") == []
    assert deps("requirements.txt", None) == []


def test_cap_200_sorted():
    text = "\n".join(f"pkg{i:04d}" for i in range(300, 0, -1))
    names = deps("requirements.txt", text)
    assert len(names) == 200 and names == sorted(names)


def test_dependencies_section_failure_isolated_and_none():
    files = {"package.json": "{bad", "requirements.txt": "a\nb"}
    assert dg._dependencies_section(files) == "- requirements.txt: a, b"
    assert dg._dependencies_section({"package.json": "{bad"}) == "Not Found"
    assert dg._dependencies_section({}) == "Not Found"


def test_languages_blank_ignored():
    assert dg._tech_stack(("", " ")) == "Not Found"
    assert dg._tech_stack(()) == "Not Found"
