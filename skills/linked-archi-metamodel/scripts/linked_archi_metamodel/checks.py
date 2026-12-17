"""What the skill checks besides the studio's own checks.

The studio's `lint` is the check of a project: undefined references, duplicate ids, cycles, rules a parent does
not allow, unknown shapes and line ends, and the rest. These add what matters when an agent drafts the file and a
person fine-tunes it: that the file is in the form the studio saves (else the person's first save rewrites it),
where the documents will be published, and what the command line cannot check.
"""
from __future__ import annotations

from . import project as proj

LEVELS = ("error", "warning", "info")
#: The namespace of Linked.Archi's own languages. A metamodel published under it would claim to be one of them.
LINKED_ARCHI = "https://meta.linked.archi/"
#: The languages the studio's command line bundles, by prefix: a reference into one of them is checked by `lint`.
CHECKED_BASES = {"am4"}


def finding(level, tab, ident, message):
    return {"level": level, "source": "skill", "tab": tab, "id": ident, "message": message}


def form(project: dict, text: str) -> list[dict]:
    """Whether the file is written as the studio saves it."""
    try:
        expected = proj.dumps(proj.normalize(project))
    except proj.ProjectError as e:
        return [finding("error", "overview", "", str(e))]
    if text == expected:
        return []
    differing = sum(1 for a, b in zip(text.splitlines(), expected.splitlines()) if a != b)
    differing += abs(len(text.splitlines()) - len(expected.splitlines()))
    return [finding("warning", "overview", "",
                    f"The file is not in the form Metamodel Studio saves ({differing} line(s) differ): the person's "
                    "first save would rewrite it. `la-metamodel format` writes it so.")]


def placement(project: dict) -> list[dict]:
    """Where the documents will live, and who they are by."""
    meta = project["meta"]
    out = []
    base = meta.get("baseIri") or ""
    if base.startswith(LINKED_ARCHI):
        out.append(finding("warning", "overview", "",
                           f"The base IRI {base} is under {LINKED_ARCHI}, the namespace of Linked.Archi's own "
                           "languages. Publish a metamodel of your own under a domain you control."))
    if not meta.get("license"):
        out.append(finding("info", "overview", "",
                           "No licence: the documents will state none. Ask which one applies (for example "
                           "https://creativecommons.org/licenses/by/4.0/) before they are published."))
    if not meta.get("creator"):
        out.append(finding("info", "overview", "", "No creator: the documents will name nobody as their author."))
    return out


def unchecked_references(project: dict) -> list[dict]:
    """References into languages the command line does not bundle: lint cannot say whether they exist."""
    prefixes = {i.get("prefix") for i in project["meta"]["imports"] if isinstance(i, dict)}
    unchecked = sorted(p for p in prefixes if p and p not in CHECKED_BASES)
    if not unchecked:
        return []
    refs = []
    for e in project["elements"]:
        refs += [r for r in e.get("parents", []) if isinstance(r, str) and r.split(":", 1)[0] in unchecked]
    for r in project["relationships"]:
        parent = r.get("parent") or ""
        if parent.split(":", 1)[0] in unchecked:
            refs.append(parent)
    if not refs:
        return []
    shown = ", ".join(sorted(set(refs))[:8]) + (" …" if len(set(refs)) > 8 else "")
    return [finding("info", "overview", "",
                    f"Not checked: {shown}. The command line knows ArchiMate 4.0 only; `la-metamodel types` on "
                    "the language's documents lists its types, and the studio's page checks them once the "
                    "language is loaded under Overview › Extending other languages.")]


def own(project: dict, text: str | None = None) -> list[dict]:
    """The skill's findings for a normalized project; `text`, the file as written, adds the check of its form."""
    out = form(project, text) if text is not None else []
    return out + placement(project) + unchecked_references(project)


def tally(findings: list[dict]) -> dict:
    return {level: sum(1 for f in findings if f["level"] == level) for level in LEVELS}


def ordered(findings: list[dict]) -> list[dict]:
    """Errors first, then warnings, then the rest, each in the order found."""
    rank = {level: i for i, level in enumerate(LEVELS)}
    return sorted(findings, key=lambda f: rank.get(f["level"], len(LEVELS)))


def line(f: dict) -> str:
    where = f["tab"] + (f" {f['id']}" if f.get("id") else "")
    return f"  {f['level']:<7} {where}: {f['message']}"
