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

from . import checks, project as proj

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
_COVERED = {"format", "meta", "rules", "taxonomy", "forms"} | {path.split(".")[0] for path, _, _ in LISTS}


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


def _form_names(project, ident):
    """The names a form may give `ident`, as the studio's renameRef reads them (updateFormConcepts): its id, its CURIE
    and its IRI, each mapped to the form it has."""
    curie, namespace = f"{project['meta'].get('prefix')}:", proj.concept_namespace(project)
    return {ident: "", curie + ident: curie, namespace + ident: namespace}


def _form_references(project):
    """Each place a form names a concept: (form, key, the field's position or None, the name), for its
    targetClasses and for a field's path and value class."""
    for node in (project.get("forms") or {}).get("nodes", []):
        if not isinstance(node, dict):
            continue
        for name in node.get("targetClasses") if isinstance(node.get("targetClasses"), list) else []:
            yield node, "targetClasses", None, name
        for i, field in enumerate(node.get("fields") if isinstance(node.get("fields"), list) else []):
            for key in ("path", "class"):
                if isinstance(field, dict) and isinstance(field.get(key), str):
                    yield node, key, i, field[key]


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
        names = _form_names(project, old)
        for node, key, i, name in list(_form_references(project)):
            if isinstance(name, str) and name in names:
                renamed = names[name] + new
                if i is None:
                    node["targetClasses"] = [renamed if x == name else x for x in node["targetClasses"]]
                else:
                    node["fields"][i][key] = renamed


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
        names = _form_names(project, ident)
        for node, key, i, name in _form_references(project):
            if isinstance(name, str) and name in names:
                found.add(("forms", str(node.get("id")), key if i is None else f"{key} of field {i + 1}"))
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


def _names(values) -> str:
    return ", ".join(str(v) for v in values) if isinstance(values, list) else ""


def summary(path, item) -> str:
    """What an added item is, in a line: enough to see what the person made without opening the file."""
    if path == "elements":
        parts = ["abstract" if item.get("abstract") else ""]
        parts.append(f"a kind of {_names(item.get('parents'))}" if item.get("parents") else "")
        parts.append(f"in {_names(item.get('categories'))}" if item.get("categories") else "")
    elif path == "relationships":
        ends = f"{_names(item.get('domain')) or '?'} → {_names(item.get('range')) or '?'}"
        parts = [item.get("predicate") or "", ends, f"a kind of {item['parent']}" if item.get("parent") else ""]
    elif path == "attributes":
        parts = [item.get("datatype") or "xsd:string", "required" if item.get("required") else "optional",
                 "repeatable" if item.get("multiple") else "single",
                 f"on {_names(item.get('domain'))}" if item.get("domain") else "",
                 f"values {_names(item.get('values'))}" if item.get("values") else ""]
    elif path == "taxonomy.categories":
        parts = [f"under {item['parent']}" if item.get("parent") else "a root",
                 f"stands for {item['standsFor']}" if item.get("standsFor") else ""]
    elif path == "viewpoints":
        parts = [f"shows {_names(item.get('concepts'))}" if item.get("concepts") else ""]
    elif path == "imports":
        parts = [item.get("namespace") or ""]
    else:
        parts = []
    label = item.get("label") if isinstance(item.get("label"), str) else ""
    return "; ".join(str(x) for x in [f'"{label}"' if label else ""] + parts if x)


def compare_list(before, after, path, key="id"):
    a, b = _items(before, path, key), _items(after, path, key)
    kept_a = [i for i in a if i in b]
    kept_b = [i for i in b if i in a]
    added = [i for i in b if i not in a]
    return {"added": added, "removed": [i for i in a if i not in b], "renamed": [],
            "changed": {i: fields(a[i], b[i]) for i in kept_a if a[i] != b[i]}, "reordered": kept_a != kept_b,
            "summaries": {i: summary(path, b[i]) for i in added}}


def form_summary(node) -> str:
    """A form of the studio's Forms tab in a line: what it targets, and each field with all the page edits of it:
    its value, counts, group, order and label."""
    targets = _names(node.get("targetClasses")) or "nothing (nested)"
    out = []
    for f in node.get("fields") if isinstance(node.get("fields"), list) else []:
        if not isinstance(f, dict):
            continue
        # Every kind of value it names, so that a datatype left beside a value class shows.
        value = ", ".join(str(x) for x in (f.get("class"), f"form {f['node']}" if f.get("node") else "",
                                           f.get("datatype")) if x)
        low, high = f.get("minCount"), f.get("maxCount")
        counts = "" if low is None and high is None else f" {low if low is not None else 0}..{high if high is not None else '*'}"
        names = f.get("names") if isinstance(f.get("names"), dict) else {}
        more = ", ".join(x for x in (f"group {f['group']}" if f.get("group") else "",
                                     f"order {f['order']}" if f.get("order") is not None else "",
                                     "named " + ", ".join(f'"{v}"' for v in names.values()) if names else "") if x)
        out.append(f"{f.get('path') or '?'}" + (f" → {value}" if value else "") + counts + (f" ({more})" if more else ""))
    return f"targets {targets}: " + ("; ".join(out) if out else "no fields")


def compare_forms(before, after):
    """The forms added, removed and changed, each shown in full, and the field groups by id."""
    def nodes(forms):
        return {n["id"]: _form_node(n) for n in (forms or {}).get("nodes", [])
                if isinstance(n, dict) and isinstance(n.get("id"), str)}

    def groups(forms):
        return {g["id"]: g for g in (forms or {}).get("groups", []) if isinstance(g, dict) and isinstance(g.get("id"), str)}

    a, b = nodes(before), nodes(after)
    ga, gb = groups(before), groups(after)
    return {
        "added": {i: form_summary(b[i]) for i in b if i not in a},
        "removed": [i for i in a if i not in b],
        "changed": {i: {"before": form_summary(a[i]), "after": form_summary(b[i])} for i in a if i in b and a[i] != b[i]},
        "groups": {"added": [i for i in gb if i not in ga], "removed": [i for i in ga if i not in gb],
                   "changed": [i for i in ga if i in gb and ga[i] != gb[i]]},
    }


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


#: The texts of an item that may still use a name that went. Not labels, where the person renames, nor change and
#: history notes, which may name what went on purpose.
TEXTS = ("definition", "scopeNote", "example", "predicateLabel", "predicateDefinition")
META_TEXTS = ("title", "description", "scopeNote", "frameworkLabel")
#: Words too common to say that a text still means what went: the small words of labels and predicates.
COMMON = {"the", "and", "for", "with", "from", "into", "onto", "upon", "has", "have", "had", "its", "are", "was",
          "were", "been", "being", "not", "can", "may", "must", "will", "would", "should", "could", "does", "did",
          "but", "all", "any", "each", "per", "via", "this", "that", "these", "those", "than", "then", "them", "they",
          "their", "there", "other", "such", "also", "only", "which", "what", "when", "where", "who", "whose", "over",
          "under", "about", "after", "before", "between", "within", "without"}
#: What a relationship looks like: its line and its ends, not its colour.
LOOK = ("line", "source", "target")


def _variants(phrase: str) -> set[str]:
    """A phrase and its plural or singular, as a text may use it: port and ports, class and classes, policy and
    policies."""
    out = {phrase, phrase + "s", phrase + "es"}
    if len(phrase) > 2 and phrase.endswith("y") and phrase[-2] not in "aeiou":
        out.add(phrase[:-1] + "ies")
    if phrase.endswith("ies"):
        out.add(phrase[:-3] + "y")
    if phrase.endswith("es") and phrase[:-2].endswith(("s", "x", "z", "ch", "sh")):
        out.add(phrase[:-2])
    if phrase.endswith("s"):
        out.add(phrase[:-1])
    # Fewer than three letters, or a small word, says nothing: "notes" is not looked for as "not".
    return {v for v in out if len(v) >= 3 and v not in COMMON}


def _values(value) -> list[str]:
    """An attribute's values as texts; the studio writes each as a string."""
    return [str(x) for x in value if isinstance(x, (str, int, float))] if isinstance(value, list) else []


def _look(style) -> dict:
    return {k: (style if isinstance(style, dict) else {}).get(k) for k in LOOK}


#: What `loose_ends` compares of a relationship's look; public for the command's reading of the studio's template.
LOOK_OF = _look


def _drawn(look: dict) -> str:
    return f"{look.get('line')}, source end {look.get('source')}, target end {look.get('target')}"


def _form_node(node: dict) -> dict:
    """A form as the generator reads it: a value the page leaves empty when one is cleared ("", {}, []) is none."""
    if not isinstance(node.get("fields"), list):
        return node
    empty = lambda v: v is None or (isinstance(v, (str, dict, list)) and not v)  # noqa: E731
    return dict(node, fields=[{k: v for k, v in f.items() if not empty(v)} if isinstance(f, dict) else f
                              for f in node["fields"]])


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def loose_ends(a: dict, b: dict, renamed: dict, looks: dict | None = None) -> dict:
    """What the changes from `a` (renames applied) to `b` may have left behind, to look at and put to the person.

    Texts that still use a name that went: of an item removed (its id, its label and a relationship's predicate),
    a word an id, a label or a predicate lost, a value removed. A name still in an id, a label or a predicate that is
    there is skipped: removing Port leaves "output port" right. But an item's own id keeps no word its label or its
    predicate lost: Team labelled Crew leaves the texts that say team. And a relationship whose parent changed while
    its line and ends did not, unless it is drawn as the new parent is already: a relationship of the project's, or
    one of an extended language's whose look `looks` gives ({"am4:Flow": {"line": …, "source": …, "target": …}}).
    And an attribute whose values changed while its definition did not.
    """
    kept: dict[str, set] = {}
    for path, key, _ in LISTS:
        for ident, item in _items(b, path, key).items():
            for part, name in (("id", ident), ("label", item.get("label")), ("predicate", item.get("predicate"))):
                if isinstance(name, str):
                    kept.setdefault(checks.spoken(name), set()).add((path, ident, part))
    gone: dict[str, str] = {}

    def went(name, why, own=None):
        """`own`, (path, id): the item whose label or predicate lost the word, and whose id does not keep it."""
        phrase = checks.spoken(name)
        if len(phrase) < 3 or phrase in COMMON or phrase in gone:
            return
        mine = {own + ("id",)} if own else set()
        forms = _variants(phrase)
        if any(owners - mine and any(f" {x} " in f" {k} " for x in forms) for k, owners in kept.items()):
            return
        gone[phrase] = why

    for path, key, _ in LISTS:
        if key != "id":
            continue
        before, after = _items(a, path, key), _items(b, path, key)
        was = {r["to"]: r["from"] for r in renamed.get(path, [])}
        for ident, old in before.items():
            label, predicate = _text(old.get("label")), _text(old.get("predicate"))
            new = after.get(ident)
            if new is None:
                for name in (label, ident, predicate):
                    went(name, f"{ident}, removed from {path}")
                continue
            for word in sorted(checks.words(was.get(ident, "")) - checks.words(ident)):
                went(word, f"{ident} was {was[ident]}")
            new_label = _text(new.get("label"))
            for word in sorted(checks.words(label) - checks.words(new_label)):
                went(word, f'{ident}\'s label was "{label}", now "{new_label}"', (path, ident))
            if path == "relationships":
                new_predicate = _text(new.get("predicate"))
                for word in sorted(checks.words(predicate) - checks.words(new_predicate)):
                    went(word, f"{ident}'s predicate was {predicate}, now {new_predicate}", (path, ident))
            if path == "attributes":
                # A text names a value by its words: while they are still a value's, the text is still right.
                now = {checks.spoken(v) for v in _values(new.get("values"))}
                for value in _values(old.get("values")):
                    if checks.spoken(value) not in now:
                        went(value, f'{ident}\'s value "{value}", removed')

    places: dict[str, list[str]] = {phrase: [] for phrase in gone}

    def look(where, text):
        said = f" {checks.spoken(text)} "
        for phrase in gone:
            if any(f" {x} " in said for x in _variants(phrase)):
                places[phrase].append(where)

    for field in META_TEXTS:
        look(f"meta.{field}", b["meta"].get(field))
    look("taxonomy.label", b["taxonomy"].get("label"))
    for path, key, _ in LISTS:
        for ident, item in _items(b, path, key).items():
            for field in TEXTS:
                look(f"{ident}.{field}", item.get(field))

    items = []
    before_rel, after_rel = _items(a, "relationships", "id"), _items(b, "relationships", "id")
    for ident, rel in after_rel.items():
        old, parent = before_rel.get(ident), rel.get("parent") if isinstance(rel.get("parent"), str) else ""
        if not old or (old.get("parent") or "") == parent or _look(old.get("style")) != _look(rel.get("style")):
            continue
        drawn = _look(after_rel[parent].get("style")) if parent in after_rel else (looks or {}).get(parent)
        if drawn is not None and drawn == _look(rel.get("style")):
            continue  # drawn as its new parent is already
        text = f"its parent changed ({old.get('parent') or 'none'} -> {parent or 'none'}), its line and ends did not"
        items.append({"id": ident, "text": text + (f": {parent} is drawn {_drawn(drawn)}" if drawn else "")})
    before_attr = _items(a, "attributes", "id")

    def said(attr):
        # Values in other capitals are the same values, but not values that differ by a sign (<1d, >1d).
        return {v.casefold() for v in _values(attr.get("values"))}

    for ident, attr in _items(b, "attributes", "id").items():
        old = before_attr.get(ident)
        if old and attr.get("definition") and old.get("definition") == attr.get("definition") \
                and said(old) != said(attr):
            items.append({"id": ident, "text": "its values changed, its definition did not"})
    return {"texts": [{"name": p, "why": gone[p], "places": places[p]} for p in gone if places[p]], "items": items}


def compare(before: dict, after: dict, looks: dict | None = None) -> dict:
    """The changes from `before` to `after`, two projects as read from their files; `looks`, the line and ends of
    the extended languages' relationship types, by CURIE, as `loose_ends` reads them."""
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
        "forms": compare_forms(a.get("forms"), b.get("forms")),
        "other": [k for k in list(a) + [k for k in b if k not in a] if k not in _COVERED and a.get(k) != b.get(k)],
    }
    for path, key, _ in LISTS:
        change = compare_list(a, b, path, key)
        change["renamed"] = renamed.get(path, [])
        if _changed(change):
            result["lists"][path] = change
    result["looseEnds"] = loose_ends(a, b, renamed, looks)
    return result


def count(result: dict) -> int:
    """How many changes `compare` found."""
    n = len(result["meta"]) + len(result["taxonomy"]) + len(result["other"])
    n += sum(len(v) for v in result["rules"]["added"].values()) + sum(len(v) for v in result["rules"]["removed"].values())
    for change in list(result["lists"].values()) + ([result["imports"]] if result["imports"] else []):
        n += len(change["added"]) + len(change["removed"]) + len(change["renamed"]) + len(change["changed"])
        n += 1 if change["reordered"] else 0
    forms = result.get("forms") or {}
    n += len(forms.get("added", {})) + len(forms.get("removed", [])) + len(forms.get("changed", {}))
    n += sum(len(v) for v in (forms.get("groups") or {}).values())
    return n


def _list_lines(title, change):
    lines = [title]
    lines += [f"  > {r['from']} renamed {r['to']}, with every reference to it" for r in change["renamed"]]
    summaries = change.get("summaries") or {}
    lines += [f"  + {i}" + (f": {summaries[i]}" if summaries.get(i) else "") for i in change["added"]]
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
    forms = result.get("forms") or {}
    groups = forms.get("groups") or {}
    if forms.get("added") or forms.get("removed") or forms.get("changed") or any(groups.values()):
        lines.append("forms (the studio's Forms tab: what a shape requires of a type)")
        lines += [f"  + {i}: {line}" for i, line in forms.get("added", {}).items()]
        lines += [f"  - {i}" for i in forms.get("removed", [])]
        lines += [f"  ~ {i}: {c['before']} -> {c['after']}" for i, c in forms.get("changed", {}).items()]
        for sign, key in (("+", "added"), ("-", "removed"), ("~", "changed")):
            lines += [f"  {sign} field group {i}" for i in groups.get(key, [])]
    for key in result["other"]:
        lines.append(f"{key}\n  ~ changed")
    ends = result.get("looseEnds") or {}
    if ends.get("texts") or ends.get("items"):
        lines.append("to look at (what the changes may have left behind)")
        lines += [f'  ? "{t["name"]}" ({t["why"]}) is still in {", ".join(t["places"])}' for t in ends.get("texts", [])]
        lines += [f"  ? {i['id']}: {i['text']}" for i in ends.get("items", [])]
    return "\n".join(lines) + ("\n" if lines else "")
