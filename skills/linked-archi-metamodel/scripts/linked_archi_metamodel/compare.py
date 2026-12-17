"""What changed between two versions of a project, item by item: what a person changed in the studio.

Both versions are normalized first, so a difference is a change of content and never of the file's form. Items
are matched by id (an external concept by its `ref`, an import by its prefix). The studio renames an id together
with every reference to it, so an item that was removed while one like it was added is reported as renamed, and
the references the rename changed are not reported again: what is left is what the person changed. "Like it" is,
in turn: the same but for its id; the same label; the same definition; referred to in exactly the places the
removed one was, which is what a rename in the studio leaves when the label and definition changed too.
"""
from __future__ import annotations

import copy
import json

from . import project as proj

#: The lists compared item by item: (path, the key that identifies an item, the scope its ids belong to).
LISTS = (
    ("elements", "id", "concept"),
    ("relationships", "id", "concept"),
    ("attributes", "id", "concept"),
    ("taxonomy.categories", "id", "taxonomy"),
    ("proposalOrders", "id", "taxonomy"),
    ("shapes", "id", "notation"),
    ("stakeholders", "id", "viewpoint"),
    ("concerns", "id", "viewpoint"),
    ("purposes", "id", "viewpoint"),
    ("viewpointCategories", "id", "viewpoint"),
    ("viewpoints", "id", "viewpoint"),
    ("externalConcepts", "ref", None),
)
#: Where each scope's ids are referred to (the studio's SCOPES): lists of ids, and single ids.
REFERENCES = {
    "concept": {
        "fields": [("elements", "parents"), ("relationships", "domain"), ("relationships", "range"),
                   ("viewpoints", "concepts"), ("externalConcepts", "parents"), ("attributes", "domain"),
                   ("proposalOrders", "members"), ("proposalOrders", "domain"), ("proposalOrders", "range"),
                   ("taxonomy.categories", "memberOrder")],
        "scalars": [("relationships", "parent"), ("taxonomy.categories", "standsFor")],
    },
    "taxonomy": {
        "fields": [("elements", "categories"), ("relationships", "categories"), ("taxonomy.categories", "categoryOrder"),
                   ("taxonomy.paletteGrouping", "members"), ("taxonomy.diagramGroupOrder", "members")],
        "scalars": [("taxonomy.categories", "parent")],
    },
    "viewpoint": {
        "fields": [("viewpoints", "stakeholders"), ("viewpoints", "concerns"), ("viewpoints", "purposes"),
                   ("viewpoints", "categories"), ("stakeholders", "concerns")],
        "scalars": [("viewpointCategories", "parent")],
    },
    "notation": {"fields": [], "scalars": []},
}
#: Lists of names in which the order means something: an order of members, or the order the studio shows.
ORDERED = {"members", "categoryOrder", "memberOrder", "values"}
_COVERED = {"format", "meta", "rules", "taxonomy"} | {path.split(".")[0] for path, _, _ in LISTS}


def _at(project, path):
    """The items of a list; the palette grouping and the diagram group order count as one item each."""
    if path in ("taxonomy.paletteGrouping", "taxonomy.diagramGroupOrder"):
        found = project["taxonomy"].get(path.split(".", 1)[1])
        return [found] if isinstance(found, dict) else []
    node = project
    for part in path.split("."):
        node = node.get(part, []) if isinstance(node, dict) else []
    return node if isinstance(node, list) else []


def short(value, width=70):
    """A value as JSON; a text in full, as the change may be at its end, and anything else cut at `width`."""
    text = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        return text
    return text if len(text) <= width else text[: width - 1] + "…"


# ------------------------------------------------------------------ renames


def _items(project, path, key):
    found = {}
    for item in _at(project, path):
        if isinstance(item, dict) and isinstance(item.get(key), str):
            found.setdefault(item[key], item)
    return found


def _without(item, key):
    return {k: v for k, v in item.items() if k != key}


def rename(project, scope, old, new):
    """`old` renamed `new` wherever the scope refers to it, as the studio's renameRef does (in place)."""
    swap = lambda x: new if x == old else x  # noqa: E731
    for path, field in REFERENCES[scope]["fields"]:
        for item in _at(project, path):
            if isinstance(item, dict) and isinstance(item.get(field), list):
                item[field] = [swap(x) for x in item[field]]
    for path, field in REFERENCES[scope]["scalars"]:
        for item in _at(project, path):
            if isinstance(item, dict) and item.get(field) == old:
                item[field] = new
    if scope == "notation":
        for e in project["elements"]:
            if isinstance(e.get("notation"), dict) and e["notation"].get("shape") == old:
                e["notation"]["shape"] = new
    if scope == "concept":
        rules = project["rules"]
        if old in rules:
            project["rules"] = rules = {(new if k == old else k): v for k, v in rules.items()}
        for rel, pairs in rules.items():
            if isinstance(pairs, list):
                rules[rel] = ["|".join(swap(x) for x in pair.split("|", 1)) if isinstance(pair, str) else pair
                              for pair in pairs]


def where(project, scope, ident):
    """The places `ident` is referred to in its scope, as the studio's renameRef finds them; the item `ident` names
    itself appears as "<self>", so that the places before and after a rename compare equal."""
    me = lambda x: "<self>" if x == ident else x  # noqa: E731
    found = set()
    for path, field in REFERENCES[scope]["fields"]:
        for item in _at(project, path):
            if isinstance(item, dict) and isinstance(item.get(field), list) and ident in item[field]:
                found.add((path, me(item.get("id") or item.get("ref") or ""), field))
    for path, field in REFERENCES[scope]["scalars"]:
        for item in _at(project, path):
            if isinstance(item, dict) and item.get(field) == ident:
                found.add((path, me(item.get("id") or ""), field))
    if scope == "notation":
        for e in project["elements"]:
            if isinstance(e.get("notation"), dict) and e["notation"].get("shape") == ident:
                found.add(("elements", e.get("id"), "notation.shape"))
    if scope == "concept":
        for rel, pairs in project["rules"].items():
            for pair in pairs if isinstance(pairs, list) else []:
                if not isinstance(pair, str) or "|" not in pair:
                    continue
                source, target = pair.split("|", 1)
                if ident in (rel, source, target):
                    found.add(("rules", me(rel), f"{me(source)}|{me(target)}"))
    return found


def _match(old_item, candidates, key, before=None, after=None, scope=None):
    """The added item `old_item` most likely became: the same but for its id, else the one with its label, else the
    one with its definition, else the one referred to in exactly the places it was (given both projects)."""
    same = [c for c in candidates if _without(old_item, key) == _without(c, key)]
    if len(same) == 1:
        return same[0], True
    for field in ("label", "definition"):
        value = old_item.get(field)
        same = [c for c in candidates if value and c.get(field) == value]
        if len(same) == 1:
            return same[0], False
    if before is not None and scope is not None:
        places = where(before, scope, old_item[key])
        same = [c for c in candidates if places and where(after, scope, c[key]) == places]
        if len(same) == 1:
            return same[0], False
    return None, False


def renames(a, b):
    """The renames from `a` to `b`, list by list, and `a` with them made, so that it compares with `b` by id."""
    found = {}
    a = copy.deepcopy(a)
    for path, key, scope in LISTS:
        if scope is None:
            continue
        old_items, new_items = _items(a, path, key), _items(b, path, key)
        removed = [i for i in old_items if i not in new_items]
        added = [new_items[i] for i in new_items if i not in old_items]
        for old in removed:
            # Compared with the references the renames so far have changed.
            match, _ = _match(old_items[old], added, key, a, b, scope)
            if match is None:
                continue
            added.remove(match)
            new = match[key]
            found.setdefault(path, []).append({"from": old, "to": new})
            old_items[old][key] = new
            rename(a, scope, old, new)
    return found, a


# ------------------------------------------------------------------ fields and lists


def _list_change(before, after):
    """How a list of names changed: added, removed, and whether the order changed."""
    if not all(isinstance(x, str) for x in before + after):
        return None
    added = [x for x in after if x not in before]
    removed = [x for x in before if x not in after]
    kept_before = [x for x in before if x in after]
    kept_after = [x for x in after if x in before]
    return {"added": added, "removed": removed, "reordered": kept_before != kept_after}


def fields(before, after, prefix=""):
    """The fields of two objects that differ, as {field, before, after} and, for lists of names, added/removed."""
    out = []
    for key in list(before) + [k for k in after if k not in before]:
        a, b = before.get(key), after.get(key)
        if a == b:
            continue
        name = prefix + key
        if isinstance(a, dict) and isinstance(b, dict):
            out += fields(a, b, name + ".")
            continue
        change = {"field": name, "before": a, "after": b}
        if isinstance(a, list) and isinstance(b, list):
            listed = _list_change(a, b)
            if listed is not None:
                change.update(listed)
                change["ordered"] = key in ORDERED
        out.append(change)
    return out


def describe_field(change) -> str:
    if "added" in change:
        parts = [f"+{x}" for x in change["added"]] + [f"-{x}" for x in change["removed"]]
        if change["reordered"]:
            parts.append("order changed")
        return f"{change['field']}: " + " ".join(parts)
    return f"{change['field']}: {short(change['before'])} -> {short(change['after'])}"


def compare_list(before, after, path, key="id"):
    a, b = _items(before, path, key), _items(after, path, key)
    kept_a = [i for i in a if i in b]
    kept_b = [i for i in b if i in a]
    return {"added": [i for i in b if i not in a], "removed": [i for i in a if i not in b], "renamed": [],
            "changed": {i: fields(a[i], b[i]) for i in kept_a if a[i] != b[i]}, "reordered": kept_a != kept_b}


def compare_rules(before, after):
    out = {"added": {}, "removed": {}}
    for rel in list(before) + [r for r in after if r not in before]:
        a = before.get(rel) if isinstance(before.get(rel), list) else []
        b = after.get(rel) if isinstance(after.get(rel), list) else []
        plus = [x for x in b if x not in a]
        minus = [x for x in a if x not in b]
        if plus:
            out["added"][rel] = plus
        if minus:
            out["removed"][rel] = minus
    return out


def _changed(change) -> bool:
    return any(change[k] for k in ("added", "removed", "renamed", "changed", "reordered"))


def compare(before: dict, after: dict) -> dict:
    """The changes from `before` to `after`, two projects as read from their files."""
    b = proj.normalize(after)
    renamed, a = renames(proj.normalize(before), b)
    meta_a = {k: v for k, v in a["meta"].items() if k != "imports"}
    meta_b = {k: v for k, v in b["meta"].items() if k != "imports"}
    imports = compare_list({"imports": a["meta"]["imports"]}, {"imports": b["meta"]["imports"]}, "imports", "prefix")
    result = {
        "meta": fields(meta_a, meta_b),
        "imports": imports if _changed(imports) else None,
        "lists": {},
        "rules": compare_rules(a["rules"], b["rules"]),
        "taxonomy": fields({k: v for k, v in a["taxonomy"].items() if k != "categories"},
                           {k: v for k, v in b["taxonomy"].items() if k != "categories"}, "taxonomy."),
        "other": [k for k in list(a) + [k for k in b if k not in a] if k not in _COVERED and a.get(k) != b.get(k)],
    }
    for path, key, _ in LISTS:
        change = compare_list(a, b, path, key)
        change["renamed"] = renamed.get(path, [])
        if _changed(change):
            result["lists"][path] = change
    return result


def count(result: dict) -> int:
    """How many changes `compare` found."""
    n = len(result["meta"]) + len(result["taxonomy"]) + len(result["other"])
    n += sum(len(v) for v in result["rules"]["added"].values()) + sum(len(v) for v in result["rules"]["removed"].values())
    for change in list(result["lists"].values()) + ([result["imports"]] if result["imports"] else []):
        n += len(change["added"]) + len(change["removed"]) + len(change["renamed"]) + len(change["changed"])
        n += 1 if change["reordered"] else 0
    return n


def _list_lines(title, change):
    lines = [title]
    lines += [f"  > {r['from']} renamed {r['to']}, with every reference to it" for r in change["renamed"]]
    lines += [f"  + {i}" for i in change["added"]]
    lines += [f"  - {i}" for i in change["removed"]]
    for ident, changes in change["changed"].items():
        lines.append(f"  ~ {ident}: " + "; ".join(describe_field(c) for c in changes))
    if change["reordered"]:
        lines.append("  ~ the order of the list changed")
    return lines


def text(result: dict) -> str:
    """The changes for a person or an agent to read, one line each."""
    lines = []
    if result["meta"]:
        lines.append("meta")
        lines += [f"  ~ {describe_field(c)}" for c in result["meta"]]
    if result["imports"]:
        lines += _list_lines("meta.imports (the languages it extends)", result["imports"])
    for path, _, _ in LISTS:
        if path in result["lists"]:
            lines += _list_lines(path, result["lists"][path])
    rules = result["rules"]
    if rules["added"] or rules["removed"]:
        lines.append("rules (the source|target pairs a relationship may join)")
        for rel, pairs in rules["added"].items():
            lines.append(f"  + {rel}: {', '.join(pairs)}")
        for rel, pairs in rules["removed"].items():
            lines.append(f"  - {rel}: {', '.join(pairs)}")
    if result["taxonomy"]:
        lines.append("taxonomy")
        lines += [f"  ~ {describe_field(c)}" for c in result["taxonomy"]]
    for key in result["other"]:
        lines.append(f"{key}\n  ~ changed")
    return "\n".join(lines) + ("\n" if lines else "")
