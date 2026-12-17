"""What the skill checks besides the studio's own checks.

The studio's `lint` is the check of a project: undefined references, duplicate ids, cycles, rules beyond those of
a parent relationship in the same project, unknown shapes and line ends, and the rest. It does not compare rules
with those of a parent in an extended language. These add what matters when an agent drafts the file and a person
fine-tunes it: whether the file is in the form the studio saves yet (`handoff` writes it so), where the documents
will be published, and what the command line cannot check.
"""
from __future__ import annotations

import re

from . import project as proj

LEVELS = ("error", "warning", "info")
#: The namespace of Linked.Archi's own languages. A metamodel published under it would claim to be one of them.
LINKED_ARCHI = "https://meta.linked.archi/"
#: The languages the studio's command line bundles, by prefix: a reference into one of them is checked by `lint`.
CHECKED_BASES = {"am4"}
#: Hosts nobody can register (RFC 2606, RFC 6761): a base IRI under one is as much a placeholder as example.org.
RESERVED_HOST = re.compile(r"^https?://(?:[^/]*\.)?(?:example|test|invalid|localhost)(?::\d+)?/", re.IGNORECASE)
#: The placeholders the studio's own lint notes (lint.js), so that the skill does not note them twice.
STUDIO_PLACEHOLDER = re.compile(r"\.example\.|example\.(org|com|net)")


def finding(level, tab, ident, message):
    return {"level": level, "source": "skill", "tab": tab, "id": ident, "message": message}


def form(project: dict, text: str) -> list[dict]:
    """Whether the file is written as the studio saves it.

    Info, not a warning: a draft written by hand is not in that form yet, and `handoff` writes it so before the
    person opens it.
    """
    try:
        expected = proj.dumps(proj.normalize(project))
    except proj.ProjectError as e:
        return [finding("error", "overview", "", str(e))]
    if text == expected:
        return []
    differing = sum(1 for a, b in zip(text.splitlines(), expected.splitlines()) if a != b)
    differing += abs(len(text.splitlines()) - len(expected.splitlines()))
    return [finding("info", "overview", "",
                    f"The file is not in the form Metamodel Studio saves yet ({differing} line(s) differ). "
                    "`la-metamodel format` writes it so, and `handoff` does before handing it over.")]


def placement(project: dict) -> list[dict]:
    """Where the documents will live, and who they are by."""
    meta = project["meta"]
    out = []
    base = meta.get("baseIri") or ""
    if RESERVED_HOST.match(base) and not STUDIO_PLACEHOLDER.search(base):
        out.append(finding("info", "overview", "",
                           f"The base IRI {base} is under a name reserved for examples, which nobody can register: "
                           "a placeholder. Set the IRI the documents will be published at."))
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


def words(name: str) -> set[str]:
    """The words of an id or a label, as the studio's humanize() splits them: readsFrom, "reads from"."""
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name))
    return set(re.findall(r"[a-z0-9]+", spaced.lower()))


def ancestors(project: dict) -> dict[str, set[str]]:
    """Each element type with the types above it, its own and those of extended languages, itself included."""
    parents = {e["id"]: [p for p in e.get("parents", []) if isinstance(p, str)] for e in project["elements"]}
    found: dict[str, set[str]] = {}

    def up(ident, seen):
        if ident in found:
            return found[ident]
        out = {ident}
        for p in parents.get(ident, []):
            if p not in seen:
                out |= up(p, seen | {p})
        found[ident] = out
        return out

    for ident in parents:
        up(ident, {ident})
    return found


def relationships(project: dict) -> list[dict]:
    """What a person's edits in the studio can leave behind: the rules matrix does not change a relationship's
    domain and range, and a predicate renamed keeps the label written for the old one."""
    out = []
    above = ancestors(project)
    for r in project["relationships"]:
        rid, pred, label = r["id"], r.get("predicate") or "", r.get("predicateLabel") or ""
        if pred and label and not words(pred) & words(label):
            out.append(finding("info", "relationships", rid,
                               f'The predicate {pred} of {rid} is labelled "{label}", which has none of its words. '
                               "An empty label has the generator write the predicate's own words."))
        pairs = [x.split("|", 1) for x in project["rules"].get(rid, []) if isinstance(x, str) and "|" in x]
        for end, guide, index in (("domain", r.get("domain") or [], 0), ("range", r.get("range") or [], 1)):
            # A CURIE in the guidance may stand above a type through the extended language's own hierarchy, which
            # the project does not hold: then nothing can be said.
            if not guide or any(":" in g for g in guide):
                continue
            outside = [p for p in pairs if not (above.get(p[index], {p[index]}) & set(guide))]
            if outside:
                s, t = outside[0]
                out.append(finding("info", "relationships", rid,
                                   f"{rid} has {len(outside)} {'rule' if len(outside) == 1 else 'rules'} "
                                   f"beyond its {end} ({', '.join(guide)}), e.g. "
                                   f"{s} → {t}. The ontology names only the {end} (arch:{end}Includes): add "
                                   f"{outside[0][index]} to it, or drop the rule."))
    return out


def own(project: dict, text: str | None = None) -> list[dict]:
    """The skill's findings for a normalized project; `text`, the file as written, adds the check of its form."""
    out = form(project, text) if text is not None else []
    return out + placement(project) + relationships(project) + unchecked_references(project)


def tally(findings: list[dict]) -> dict:
    return {level: sum(1 for f in findings if f["level"] == level) for level in LEVELS}


def ordered(findings: list[dict]) -> list[dict]:
    """Errors first, then warnings, then the rest, each in the order found."""
    rank = {level: i for i, level in enumerate(LEVELS)}
    return sorted(findings, key=lambda f: rank.get(f["level"], len(LEVELS)))


def line(f: dict) -> str:
    where = f["tab"] + (f" {f['id']}" if f.get("id") else "")
    return f"  {f['level']:<7} {where}: {f['message']}"
