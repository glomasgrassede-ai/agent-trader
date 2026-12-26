"""La documentation ne doit ni pointer dans le vide, ni citer un ADR absent."""

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
PAGES = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md")]


def test_relative_links_exist():
    broken = []
    for page in PAGES:
        for target in re.findall(r"\]\(([^)#\s]+)", page.read_text("utf-8")):
            if "://" not in target and not (page.parent / target).exists():
                broken.append(f"{page.relative_to(ROOT)} -> {target}")
    assert broken == []


def test_cited_decisions_exist():
    known = {path.name[:4] for path in ROOT.glob("docs/adr/[0-9]*.md")}
    sources = [*PAGES, *ROOT.glob("src/**/*.py")]
    pages = [path for path in sources if path.name != "audit.md"]
    cited = {
        number
        for path in pages
        for group in re.findall(r"ADR ((?:\d{4}(?:, | et |–)?)+)", path.read_text("utf-8"))
        for number in re.findall(r"\d{4}", group)
    }
    assert cited <= known


def test_every_phase_is_in_the_master_plan():
    plan = (ROOT / "docs/V1/PLAN-IMPLEMENTATION-V1.md").read_text("utf-8")
    status = (ROOT / "docs/V1/README.md").read_text("utf-8")
    phases = [path.name for path in ROOT.glob("docs/V1/[0-9]*/")]
    assert phases
    for phase in phases:
        assert f"{phase}/README.md" in plan
        assert f"{phase}/README.md" in status
