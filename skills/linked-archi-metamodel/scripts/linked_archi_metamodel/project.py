"""The project file of Metamodel Studio (`*.studio.json`), as the studio reads and saves it.

The studio normalizes every project it opens: it fills in what a file leaves out, puts the keys in its own order,
and its *Save project* writes `JSON.stringify(project, null, 2)` and a newline. `normalize` and `dumps` here do
the same, so that a file this skill writes comes back from the studio changed only where the person changed it,
and `git diff` shows their fine-tuning and nothing else. They follow `emptyProject()` and `normalize()` of the
studio's `js/core.js` for format /4; a test compares them with the studio's own when la-studio is installed.
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

FORMAT = "linked-archi-metamodel-studio/4"
#: The formats the studio's normalize() migrates, and its own. A newer one was saved by a newer studio, whose fields
#: this module does not know: it is refused, never stamped /4 and saved without them.
KNOWN_FORMATS = tuple(f"linked-archi-metamodel-studio/{n}" for n in (1, 2, 3, 4))

LOCAL_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
PREFIX_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9.-]*$")
BASE_IRI = re.compile(r"^https?://[^\s#]+/$")

#: The prefixes every generated document declares: neither the project's prefix nor an import's may be one.
STD_PREFIXES = ("rdf", "rdfs", "owl", "xsd", "skos", "sh", "dct", "vann", "bibo", "arch", "archvp", "arch-vis",
                "arch-tax", "iso-thes")
#: What the generator appends to the project's prefix, one per document: onto, shapes, tax, viewpoints, notation,
#: manifest.
GENERATED_SUFFIXES = ("", "sh", "tax", "vp", "not", "mm")

#: Languages a project can extend with `new --extends`, pinned as the studio pins a base (its README, *Versioned
#: extensions and forms*): the studio's command line bundles ArchiMate 4.0 and checks references into it.
BASES = {
    "archimate4": {
        "prefix": "am4",
        "namespace": "https://meta.linked.archi/archimate4/onto#",
        "base": {
            "metamodelIri": "https://meta.linked.archi/archimate4/metamodel#ArchiMate4",
            "version": "4.0",
            "ontologyVersionIri": "https://meta.linked.archi/archimate4/onto/4.0#",
        },
    },
}

#: The lists of the project and, for each, the namespace its ids share (the studio's SCOPES): an id is unique
#: within its scope, and a reference names an id of the scope.
SCOPES = {
    "concept": ("elements", "relationships", "attributes"),
    "taxonomy": ("taxonomy.categories", "proposalOrders"),
    "viewpoint": ("viewpoints", "viewpointCategories", "stakeholders", "concerns", "purposes"),
    "notation": ("shapes",),
}


class ProjectError(Exception):
    """A file that is not a project this skill can read."""


def today() -> str:
    """The date in UTC, as the studio dates a project (`new Date().toISOString().slice(0, 10)`)."""
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def empty_taxonomy() -> dict:
    return {
        "label": "",
        "categories": [],
        "paletteGrouping": {"id": "PaletteGrouping", "label": "", "definition": "", "members": []},
        "diagramGroupOrder": {"id": "DiagramGroupOrder", "label": "", "definition": "", "scopeNote": "", "members": []},
    }


def empty_project(day: str | None = None) -> dict:
    """The studio's `emptyProject()`: the blank starting point, dated `day`."""
    day = day or today()
    return {
        "format": FORMAT,
        "meta": {
            "name": "MyMetamodel",
            "title": "My Metamodel",
            "slug": "my-metamodel",
            "prefix": "mm",
            "baseIri": "https://meta.example.org/my-metamodel/",
            "version": "0.1.0",
            "languageVersion": "1.0",
            "status": "draft",
            "lang": "en",
            "creator": "",
            "publisher": "",
            "license": "",
            "description": "",
            "created": day,
            "modified": day,
            "priorVersion": "",
            "frameworkLabel": "",
            "scopeNote": "",
            "historyNote": "",
            "changeNote": "",
            "imports": [],
            "manifestStakeholders": [],
            "manifestConcerns": [],
            "notationSetName": "",
            "assets": {"shapes": True, "taxonomy": True, "viewpoints": True, "notation": True},
        },
        "elements": [],
        "relationships": [],
        "attributes": [],
        "rules": {},
        "taxonomy": empty_taxonomy(),
        "proposalOrders": [],
        "shapes": [],
        "stakeholders": [],
        "concerns": [],
        "purposes": [],
        "viewpointCategories": [],
        "viewpoints": [],
        "externalConcepts": [],
    }


# The fields of each kind of item, in the studio's order, with their defaults. Functions, so that no two items
# share a default list.
def _category():
    return {"id": "", "label": "", "definition": "", "parent": "", "standsFor": "", "categoryOrder": [],
            "memberOrder": [], "orderLabel": ""}


def _viewpoint_category():
    return {"id": "", "label": "", "definition": "", "parent": ""}


def _element():
    return {"id": "", "label": "", "altLabels": [], "definition": "", "scopeNote": "", "example": "", "changeNote": "",
            "parents": [], "abstract": False, "categories": [], "notation": {}}


def _relationship():
    return {"id": "", "label": "", "predicate": "", "predicateLabel": "", "predicateDefinition": "", "notation": "",
            "parent": "", "definition": "", "scopeNote": "", "changeNote": "", "domain": [], "range": [],
            "categories": [], "style": {}}


def _proposal_order():
    return {"id": "", "label": "", "definition": "", "scopeNote": "", "members": [], "domain": [], "range": []}


def _shape():
    return {"id": "", "label": "", "definition": "", "fallback": "rectangle", "variables": "", "outline": "",
            "detail": "", "contentBox": "", "labelBox": ""}


def _attribute():
    return {"id": "", "label": "", "definition": "", "domain": [], "datatype": "xsd:string", "values": [],
            "required": False, "multiple": False, "deprecated": False}


def _viewpoint():
    return {"id": "", "label": "", "definition": "", "concepts": [], "stakeholders": [], "concerns": [],
            "purposes": [], "viewTypes": [], "categories": []}


def _stakeholder():
    return {"id": "", "label": "", "definition": "", "concerns": []}


LIST_KEYS = ("elements", "relationships", "attributes", "proposalOrders", "shapes", "stakeholders", "concerns",
             "purposes", "viewpointCategories", "viewpoints", "externalConcepts")


def _with(defaults: dict, item, where: str) -> dict:
    """`Object.assign({...defaults}, item)`: the defaults' keys first, in their order, then the item's others."""
    if not isinstance(item, dict):
        raise ProjectError(f"{where}: expected an object, found {json.dumps(item)[:60]}")
    return {**defaults, **item}


def normalize(project, day: str | None = None) -> dict:
    """What the studio makes of `project` when it opens it (`normalize()` of its core.js, format /4)."""
    if not isinstance(project, dict):
        raise ProjectError("not a studio project: the file holds no JSON object")
    base = empty_project(day)
    p = {**base, **project}
    p["format"] = FORMAT
    if not isinstance(p.get("meta"), dict):
        raise ProjectError("not a studio project: `meta` is not an object")
    meta = p["meta"] = {**base["meta"], **p["meta"]}
    meta["assets"] = {**base["meta"]["assets"], **(meta["assets"] if isinstance(meta.get("assets"), dict) else {})}
    for key in ("imports", "manifestStakeholders", "manifestConcerns"):
        if not isinstance(meta.get(key), list):
            meta[key] = []
    # Format /1 had one unscoped order of proposal: it becomes the general order.
    if isinstance(p.get("proposalOrder"), list):
        if not isinstance(project.get("proposalOrders"), list) and p["proposalOrder"]:
            p["proposalOrders"] = [{"id": "ProposalOrder", "members": list(p["proposalOrder"])}]
        del p["proposalOrder"]
    for key in LIST_KEYS:
        if not isinstance(p.get(key), list):
            p[key] = []
    if not isinstance(p.get("rules"), dict):
        p["rules"] = {}
    tax = empty_taxonomy()
    p["taxonomy"] = {**tax, **(p["taxonomy"] if isinstance(p.get("taxonomy"), dict) else {})}
    t = p["taxonomy"]
    if not isinstance(t.get("categories"), list):
        t["categories"] = []
    t["categories"] = [_with(_category(), c, "taxonomy.categories") for c in t["categories"]]
    for key in ("paletteGrouping", "diagramGroupOrder"):
        t[key] = {**tax[key], **(t[key] if isinstance(t.get(key), dict) else {})}
        if not isinstance(t[key].get("members"), list):
            t[key]["members"] = []
        if not t[key].get("id"):
            t[key]["id"] = tax[key]["id"]
    p["viewpointCategories"] = [_with(_viewpoint_category(), c, "viewpointCategories") for c in p["viewpointCategories"]]
    p["elements"] = [_with(_element(), e, "elements") for e in p["elements"]]
    relationships = []
    for r in p["relationships"]:
        out = _with(_relationship(), r, "relationships")
        style = dict(out["style"]) if isinstance(out.get("style"), dict) else {}
        # Format /1 decorated one end, the target, as `arrow`.
        if "arrow" in style:
            if "target" not in style:
                style["target"] = style["arrow"]
            del style["arrow"]
        out["style"] = style
        relationships.append(out)
    p["relationships"] = relationships
    p["proposalOrders"] = [_with(_proposal_order(), o, "proposalOrders") for o in p["proposalOrders"]]
    p["shapes"] = [_with(_shape(), s, "shapes") for s in p["shapes"]]
    p["attributes"] = [_with(_attribute(), a, "attributes") for a in p["attributes"]]
    forms = p.get("forms")
    if isinstance(forms, dict):
        groups = forms["groups"] if isinstance(forms.get("groups"), list) else []
        nodes = forms["nodes"] if isinstance(forms.get("nodes"), list) else []
        p["forms"] = {
            "groups": [_with({"id": ""}, g, "forms.groups") for g in groups],
            "nodes": [{
                "id": (n.get("id") if isinstance(n, dict) else None) or "",
                "targetClasses": list(n["targetClasses"]) if isinstance(n, dict) and isinstance(n.get("targetClasses"), list) else [],
                "fields": [_with({"path": ""}, f, "forms.nodes.fields") for f in n["fields"]]
                if isinstance(n, dict) and isinstance(n.get("fields"), list) else [],
            } for n in nodes],
        }
    else:
        p.pop("forms", None)
    p["viewpoints"] = [_with(_viewpoint(), v, "viewpoints") for v in p["viewpoints"]]
    p["stakeholders"] = [_with(_stakeholder(), s, "stakeholders") for s in p["stakeholders"]]
    return p


def _as_javascript(value):
    """JSON.parse reads 2.0 as 2, and JSON.stringify writes it so."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {k: _as_javascript(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_as_javascript(v) for v in value]
    return value


def dumps(project: dict) -> str:
    """The text the studio's *Save project* writes for `project`."""
    return json.dumps(_as_javascript(project), indent=2, ensure_ascii=False) + "\n"


def parse(text: str, where: str = "the file") -> dict:
    """A project from its text, refused if it is not one: the studio opens an object with `meta` and `elements`."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ProjectError(f"{where} is not JSON: {e}") from None
    if not isinstance(data, dict) or not isinstance(data.get("meta"), dict) or not isinstance(data.get("elements"), list):
        raise ProjectError(f"{where} is not a Metamodel Studio project: it has no `meta` object or no `elements` list")
    fmt = data.get("format")
    if fmt is not None and fmt not in KNOWN_FORMATS:
        raise ProjectError(f"{where} has format {fmt!r}: this skill reads {FORMAT} and the formats before it, so a "
                           "newer Metamodel Studio saved it. Update the skill before changing the file.")
    return data


def load(path) -> tuple[dict, str]:
    """The project in `path`, as written, and its text."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ProjectError(f"cannot read {path}: {e.strerror or e}") from None
    return parse(text, str(path)), text


def write(path, project: dict) -> None:
    Path(path).write_text(dumps(project), encoding="utf-8")


def to_local_name(text: str, lower_first: bool = False) -> str:
    """The studio's `toLocalName`: "Business Actor" -> "BusinessActor"; "serves to" -> "servesTo"."""
    words = re.sub(r"[^A-Za-z0-9]+", " ", str(text or "")).split()
    name = "".join((w[0].lower() if i == 0 and lower_first else w[0].upper()) + w[1:] for i, w in enumerate(words))
    return "_" + name if name[:1].isdigit() else name


def slugify(text: str) -> str:
    """"Data Products" -> "data-products": lower case letters, digits, '.' and '-', as the studio's slug check has it."""
    slug = re.sub(r"[^a-z0-9.]+", "-", str(text or "").lower()).strip("-.")
    return re.sub(r"-{2,}", "-", slug)


def default_prefix(title: str) -> str:
    """Initials of a title of several words ("Data Products" -> "dp"); a word's first four letters otherwise."""
    words = re.findall(r"[A-Za-z][A-Za-z0-9]*", str(title or ""))
    if len(words) >= 2:
        return "".join(w[0] for w in words[:5]).lower()
    return words[0][:4].lower() if words else ""


def generated_prefixes(prefix: str) -> list[str]:
    return [prefix + s for s in GENERATED_SUFFIXES]


def file_names(project: dict) -> dict:
    """The files `generate` writes and the name *Save project* gives the project (the studio's `fileNames`)."""
    s = project["meta"].get("slug") or "metamodel"
    return {
        "onto": f"{s}-onto.ttl",
        "shapes": f"{s}-shapes.ttl",
        "taxonomy": f"{s}-tax.ttl",
        "viewpoints": f"{s}-viewpoints.ttl",
        "notation": f"{s}-notation.ttl",
        "manifest": f"{s}-metamodel.ttl",
        "project": f"{s}.studio.json",
        "readme": "README.md",
    }


def concept_namespace(project: dict) -> str:
    """The namespace of the project's elements and relationships (`<base>onto#`)."""
    return project["meta"]["baseIri"] + "onto#"


def item_ids(project: dict, list_name: str) -> list[str]:
    """The ids of one list; `taxonomy.categories` names the taxonomy's."""
    items = project["taxonomy"]["categories"] if list_name == "taxonomy.categories" else project.get(list_name, [])
    return [i.get("id", "") for i in items if isinstance(i, dict)]


def counts(project: dict) -> dict:
    """How much the project holds, for a report."""
    return {
        "elementTypes": len(project["elements"]),
        "abstract": sum(1 for e in project["elements"] if e.get("abstract")),
        "relationshipTypes": len(project["relationships"]),
        "rules": sum(len(v) for v in project["rules"].values() if isinstance(v, list)),
        "attributes": len(project["attributes"]),
        "categories": len(project["taxonomy"]["categories"]),
        "proposalOrders": len(project["proposalOrders"]),
        "viewpoints": len(project["viewpoints"]),
    }
