"""la-metamodel: an agent drafts a metamodel as a Metamodel Studio project, and a person fine-tunes it there.

    la-metamodel doctor                       what it runs with: Python, Node.js, la-studio
    la-metamodel new PROJECT --title TITLE    start a project, written as the studio saves one
    la-metamodel types LANGUAGE|FILE...       the types of a language to extend: names and hierarchy
    la-metamodel check PROJECT                the studio's checks and the skill's, and a trial generation
    la-metamodel format PROJECT               write the file as the studio saves it
    la-metamodel handoff PROJECT              check it, and the steps for the person who fine-tunes it
    la-metamodel diff BEFORE AFTER            what changed, item by item
    la-metamodel pickup SAVED PROJECT         take the version the person saved in place of the project
    la-metamodel generate PROJECT --out DIR   the documents: ontology, shapes, taxonomy, viewpoints, notation,
                                              manifest
    la-metamodel import FILE.ttl... --out PROJECT   a published metamodel as a project, to change it

Exit status: 0 done; 1 errors found, or refused; 2 wrong usage, or la-studio missing.
"""
from __future__ import annotations

import argparse
import copy
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import COMMAND, __version__
from . import checks
from . import compare
from . import project as proj
from . import studio

OK, FAILED, USAGE = 0, 1, 2
#: Info findings shown; past this many they are counted, and --all lists them. Errors and warnings are all shown.
#: "info" is the studio's word for the level, on its Checks tab and in its command line.
NOTES_SHOWN = 15
#: A README.md the studio wrote begins so; one that does not is somebody's own.
GENERATED_README = re.compile(r"^# .* — Linked\.Archi semantic asset set$")


class Refused(Exception):
    """The command will not do what was asked; the message says why and what to do."""


def say(text: str = "") -> None:
    print(text)


def emit_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


# ------------------------------------------------------------------ shared steps


def check_project(path: Path, try_generate: bool = True) -> dict:
    """The studio's checks and the skill's of the project in `path`, and whether it generates."""
    data, text = proj.load(path)
    project = proj.normalize(data)
    command, how = studio.require()
    release = studio.version(command)
    findings, _ = studio.lint(command, path)
    findings = checks.ordered(findings + checks.own(project, text, base_letters(command, project)))
    tally = checks.tally(findings)
    generated, generate_errors = None, []
    if try_generate and tally["error"] == 0:
        with tempfile.TemporaryDirectory(prefix="la-metamodel-") as tmp:
            files, generate_errors = studio.generate(command, path, tmp)
            generated = [Path(f).name for f in files]
    return {
        "project": str(path),
        "title": project["meta"]["title"],
        "name": project["meta"]["name"],
        "prefix": project["meta"]["prefix"],
        "namespace": proj.concept_namespace(project),
        "extends": [{"prefix": i.get("prefix", ""), "namespace": i.get("namespace", ""),
                     "version": (i.get("base") or {}).get("version", "")}
                    for i in project["meta"]["imports"] if isinstance(i, dict)],
        "counts": proj.counts(project),
        "inStudioForm": text == proj.dumps(project),
        "studio": {"command": " ".join(command), "found": how, "version": release,
                   "inSeries": in_series(release)},
        "findings": findings,
        "tally": tally,
        "generated": generated,
        "generateErrors": generate_errors,
        "ok": tally["error"] == 0 and not generate_errors,
    }


def base_relationships(command, project: dict) -> dict[str, list[dict]]:
    """The relationship types of each extended language that la-studio bundles, by the prefix the project gives it,
    read from the studio's template rather than written here, so that they follow the studio."""
    out = {}
    for imp in project["meta"]["imports"]:
        if not isinstance(imp, dict):
            continue
        name = next((n for n, b in proj.BASES.items() if b["namespace"] == imp.get("namespace")), None)
        if name:
            base = studio.template(command, name)
            out[imp.get("prefix") or proj.BASES[name]["prefix"]] = [
                r for r in base.get("relationships", []) if isinstance(r, dict)]
    return out


def base_letters(command, project: dict) -> dict[str, dict[str, str]]:
    """The relationship letters of each extended language la-studio bundles: {"am4": {"c": "Composition", …}}."""
    return {prefix: {r["notation"]: r["id"] for r in rels if r.get("notation")}
            for prefix, rels in base_relationships(command, project).items()}


def base_looks(project: dict, npx: bool = True) -> dict[str, dict]:
    """The line and ends of each relationship type of the languages la-studio bundles, by CURIE, for `pickup` and
    `diff` to say how a new parent is drawn. Nothing when la-studio is not at hand, or would be fetched with npx and
    `npx` is False."""
    command, how = studio.resolve()
    if command is None or (how == "npx" and not npx):
        return {}
    try:
        return {f"{prefix}:{r['id']}": compare.LOOK_OF(r.get("style"))
                for prefix, rels in base_relationships(command, proj.normalize(project)).items() for r in rels}
    except (studio.StudioError, proj.ProjectError):
        return {}


def in_series(release) -> bool:
    """Whether la-studio's release is of the series whose projects this skill reads and writes."""
    return bool(release) and release.split(".")[:2] == studio.SERIES.split(".")


def series_note(report: dict) -> str | None:
    s = report["studio"]
    if s["inSeries"]:
        return None
    return (f"note: la-studio {s['version'] or '(no version)'} is not of the {studio.SERIES} series this skill "
            f"reads: `npm install --global {studio.NPX_PACKAGE}`, or set LA_STUDIO.")


def counted(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def describe_counts(c: dict) -> str:
    return ", ".join([
        counted(c["elementTypes"], "element type", "element types") + f" ({c['abstract']} abstract)",
        counted(c["relationshipTypes"], "relationship type", "relationship types"),
        counted(c["rules"], "rule", "rules"),
        counted(c["attributes"], "attribute", "attributes"),
        counted(c["categories"], "category", "categories"),
        counted(c["proposalOrders"], "order of proposal", "orders of proposal"),
        counted(c["viewpoints"], "viewpoint", "viewpoints"),
    ])


def print_findings(findings: list[dict], show_all: bool = False) -> None:
    tally = checks.tally(findings)
    say(", ".join([counted(tally["error"], "error", "errors"), counted(tally["warning"], "warning", "warnings"),
                   f"{tally['info']} info"]))
    notes = 0
    for f in findings:
        if f["level"] == "info" and not show_all:
            notes += 1
            if notes > NOTES_SHOWN:
                continue
        say(checks.line(f))
    if notes > NOTES_SHOWN:
        say(f"  … {notes - NOTES_SHOWN} more info (--all lists them)")


def print_report(report: dict, show_all: bool = False) -> None:
    say(f"{report['project']}: {report['title']} ({report['prefix']}: {report['namespace']})")
    say(f"  {describe_counts(report['counts'])}")
    for e in report["extends"]:
        say(f"  extends {e['prefix']}: {e['namespace']}" + (f" (version {e['version']})" if e["version"] else ""))
    say(f"  checked with la-studio {report['studio']['version'] or ''} ({report['studio']['found']})")
    if series_note(report):
        say(f"  {series_note(report)}")
    say()
    print_findings(report["findings"], show_all)
    if report["generated"] is not None:
        say()
        if report["generateErrors"]:
            say("Generation failed:")
            for line in report["generateErrors"]:
                say(f"  {line}")
        else:
            say(f"Generates {len(report['generated'])} files: {', '.join(report['generated'])}")
            say("  (a trial in a scratch folder, removed again: `la-metamodel generate FILE --out DIR` writes them "
                "to read)")


def require_file(path: str) -> Path:
    p = Path(path)
    if not p.is_file():
        raise Refused(f"no such file: {path}")
    return p


# ------------------------------------------------------------------ doctor


def node_version() -> str | None:
    node = shutil.which("node")
    if not node:
        return None
    try:
        done = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None


def cmd_doctor(args) -> int:
    node = node_version()
    command, how = studio.resolve()
    found = studio.version(command) if command else None
    report = {
        "la-metamodel": __version__,
        "python": platform.python_version(),
        "node": node,
        "studio": {"command": " ".join(command) if command else None, "found": how if command else None,
                   "version": found, "series": studio.SERIES},
        "problems": [],
        "notes": [],
    }
    major = re.match(r"v?(\d+)", node or "")
    if not node:
        report["problems"].append("Node.js was not found: la-studio needs Node.js 18 or newer.")
    elif major and int(major.group(1)) < 18:
        report["problems"].append(f"Node.js {node} is too old: la-studio needs 18 or newer.")
    if command is None:
        report["problems"].append(f"la-studio {how}")
    elif found is None:
        report["problems"].append("la-studio did not answer --version"
                                  + (": npx needs the network the first time it fetches the package." if how == "npx" else "."))
    elif found.split(".")[:2] != studio.SERIES.split("."):
        report["notes"].append(f"la-studio {found} is not of the {studio.SERIES} series this skill reads; its "
                               f"projects may differ. npm install --global {studio.NPX_PACKAGE} installs that series.")
    if args.json:
        emit_json(report)
    else:
        say(f"{COMMAND} {__version__}")
        say(f"  Python   {report['python']}")
        say(f"  Node.js  {node or 'not found'}")
        if command:
            say(f"  la-studio {found or '(no answer)'}, found by {how}: {' '.join(command)}")
        else:
            say("  la-studio not found")
        say(f"  the studio's page: {studio.serve_command(command, how) if command else 'la-studio serve'} "
            f"(then {studio.LOCAL_PAGE}), or {studio.HOSTED_PAGE}")
        for p in report["problems"]:
            say(f"  PROBLEM: {p}")
        for n in report["notes"]:
            say(f"  note: {n}")
    return USAGE if report["problems"] else OK


# ------------------------------------------------------------------ new


def identity_problems(meta: dict) -> list[str]:
    problems = []
    if not proj.LOCAL_NAME.match(meta["name"]):
        problems.append(f"--name {meta['name']!r} is not a local name (a letter or _, then letters, digits, - or _)")
    if not proj.SLUG.match(meta["slug"]):
        problems.append(f"--slug {meta['slug']!r}: lower-case letters, digits, '.' and '-' only")
    prefix = meta["prefix"]
    if not proj.PREFIX_NAME.match(prefix):
        problems.append(f"--prefix {prefix!r} is not a Turtle prefix (a letter, then letters, digits, - or _)")
    else:
        clashes = [g for g in proj.generated_prefixes(prefix) if g in proj.STD_PREFIXES]
        clashes += [i["prefix"] for i in meta["imports"] if i.get("prefix") in proj.generated_prefixes(prefix)]
        if clashes:
            problems.append(f"--prefix {prefix!r}: the documents would declare {', '.join(sorted(set(clashes)))}, "
                            "which another vocabulary uses. Choose another prefix.")
    if not proj.BASE_IRI.match(meta["baseIri"]):
        problems.append(f"--base {meta['baseIri']!r} must be an http(s) IRI that ends in '/'")
    return problems


def cmd_new(args) -> int:
    path = Path(args.project)
    if path.exists() and not args.force:
        raise Refused(f"{path} exists. Change it, or give --force to start it again.")
    title = " ".join(args.title.split())
    if not title:
        raise Refused("--title is empty")
    project = proj.empty_project()
    meta = project["meta"]
    slug = args.slug or proj.slugify(title)
    meta.update({
        "name": args.name or proj.to_local_name(title),
        "title": title,
        "slug": slug,
        "prefix": args.prefix or proj.default_prefix(title),
        "baseIri": args.base or f"https://meta.example.org/{slug}/",
        "description": args.description or "",
        "creator": args.creator or "",
        "publisher": args.publisher or "",
        "license": args.license or "",
    })
    for language in args.extends:
        meta["imports"].append(copy.deepcopy(proj.BASES[language]))
    problems = identity_problems(meta)
    if problems:
        raise Refused("the project's identity is not valid:\n  " + "\n  ".join(problems))
    project = proj.normalize(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    proj.write(path, project)
    say(f"Wrote {path}: {meta['title']} ({meta['prefix']}: {proj.concept_namespace(project)})")
    for i in meta["imports"]:
        say(f"  extends {i['prefix']}: {i['namespace']} (version {i['base']['version']})")
    expected = proj.file_names(project)["project"]
    if path.name != expected:
        say(f"  note: the studio's Save project names this project {expected}; a file of that name will come back.")
    say("Next: add elements, relationships and rules to the file, then `la-metamodel check` it.")
    return OK


# ------------------------------------------------------------------ types


def type_listing(project: dict) -> dict:
    """The types of a language: names and hierarchy, never their definitions."""
    prefix = project["meta"]["prefix"]

    def curie(ref):
        return ref if ":" in ref else f"{prefix}:{ref}"

    return {
        "language": project["meta"]["title"],
        "version": project["meta"]["version"],
        "prefix": prefix,
        "namespace": proj.concept_namespace(project),
        "elements": [{"type": curie(e["id"]), "label": e.get("label") or "",
                      "parents": [curie(p) for p in e.get("parents", []) if isinstance(p, str)],
                      "abstract": bool(e.get("abstract"))} for e in project["elements"]],
        "relationships": [{"type": curie(r["id"]), "label": r.get("label") or "",
                           "predicate": curie(r["predicate"]) if r.get("predicate") else "",
                           "parent": curie(r["parent"]) if r.get("parent") else ""}
                          for r in project["relationships"]],
    }


def titled(title: str, version: str) -> str:
    """A language's title with its version, once: ArchiMate 4.0's title already ends with it."""
    if not version or title.split()[-1:] == [version]:
        return title
    return f"{title} {version}"


def tree(items: list[dict], parents_of, describe) -> list[str]:
    known = {i["type"] for i in items}
    children: dict[str, list[dict]] = {}
    roots = []
    for item in items:
        inside = [p for p in parents_of(item) if p in known]
        if not inside:
            roots.append(item)
        for p in inside:
            children.setdefault(p, []).append(item)
    lines, seen = [], set()

    def walk(item, depth):
        if item["type"] in seen:
            lines.append("  " * depth + f"{item['type']} (listed above)")
            return
        seen.add(item["type"])
        lines.append("  " * depth + describe(item, known))
        for child in children.get(item["type"], []):
            walk(child, depth + 1)

    for item in roots:
        walk(item, 1)
    for item in items:  # in a cycle, which the studio's checks report
        if item["type"] not in seen:
            walk(item, 1)
    return lines


def describe_element(e, known) -> str:
    local = e["type"].split(":", 1)[-1]
    text = e["type"] + (f" ({e['label']})" if e["label"] and e["label"] != local else "")
    outside = [p for p in e["parents"] if p not in known]
    if outside:
        text += " < " + ", ".join(outside)
    return text + (" [abstract]" if e["abstract"] else "")


def describe_relationship(r, known) -> str:
    local = r["type"].split(":", 1)[-1]
    text = r["type"] + (f" ({r['label']})" if r["label"] and r["label"] != local else "")
    if r["parent"] and r["parent"] not in known:
        text += f" < {r['parent']}"
    return text + (f", predicate {r['predicate']}" if r["predicate"] else "")


def cmd_types(args) -> int:
    sources = args.source
    if len(sources) == 1 and sources[0] in proj.BASES:
        command, _ = studio.require()
        project = studio.template(command, sources[0])
    elif len(sources) == 1 and sources[0].endswith(".json"):
        project, _ = proj.load(require_file(sources[0]))
    else:
        for s in sources:
            require_file(s)
        command, _ = studio.require()
        project, _ = studio.imported_project(command, sources)
    listing = type_listing(proj.normalize(project))
    if args.json:
        emit_json(listing)
        return OK
    abstract = sum(1 for e in listing["elements"] if e["abstract"])
    say(f"{titled(listing['language'], listing['version'])} ({listing['prefix']}: {listing['namespace']})")
    say("Names and hierarchy only: what a type means is in the language's own documents.")
    say()
    say(f"Element types ({len(listing['elements'])}, {abstract} abstract)")
    for line in tree(listing["elements"], lambda e: e["parents"], describe_element):
        say(line)
    say()
    say(f"Relationship types ({len(listing['relationships'])})")
    for line in tree(listing["relationships"], lambda r: [r["parent"]] if r["parent"] else [], describe_relationship):
        say(line)
    return OK


# ------------------------------------------------------------------ check, format


def cmd_check(args) -> int:
    path = require_file(args.project)
    report = check_project(path, try_generate=not args.no_generate)
    if args.json:
        emit_json(report)
    else:
        print_report(report, args.all)
    return OK if report["ok"] else FAILED


def cmd_format(args) -> int:
    path = require_file(args.project)
    data, text = proj.load(path)
    expected = proj.dumps(proj.normalize(data))
    if text == expected:
        say(f"{path} is in the form Metamodel Studio saves.")
        return OK
    if args.check:
        say(f"{path} is not in the form Metamodel Studio saves: `la-metamodel format {path}` writes it so.")
        return FAILED
    path.write_text(expected, encoding="utf-8")
    say(f"Wrote {path} in the form Metamodel Studio saves.")
    return OK


# ------------------------------------------------------------------ handoff, diff, pickup


def cmd_handoff(args) -> int:
    path = require_file(args.project).resolve()
    data, text = proj.load(path)
    project = proj.normalize(data)
    formatted = proj.dumps(project)
    if text != formatted:
        path.write_text(formatted, encoding="utf-8")
        say(f"Wrote {path} in the form Metamodel Studio saves first, so that the saved version differs from it only "
            "where the person changes it.")
    report = check_project(path)
    if not report["ok"]:
        print_report(report, args.all)
        say()
        say("Not handed over: fix the errors first. The person would meet them in the studio's Checks.")
        return FAILED
    command, how = studio.require()
    saved_name = proj.file_names(project)["project"]
    tally = report["tally"]
    worth = [f for f in report["findings"] if f["level"] in ("warning", "info")]
    say(f"Hand-off: {report['title']}, to fine-tune in Metamodel Studio")
    say()
    say(f"The project: {path}")
    say(f"  {describe_counts(report['counts'])}")
    say(f"  {counted(tally['error'], 'error', 'errors')}, {counted(tally['warning'], 'warning', 'warnings')}, "
        f"{tally['info']} info; it generates {len(report['generated'] or [])} files.")
    say()
    say("For the person:")
    say(f"  1. Open Metamodel Studio on this computer: run `{studio.serve_command(command, how)}` and go to "
        f"{studio.LOCAL_PAGE}")
    say(f"     Or use {studio.HOSTED_PAGE}: nothing to install, it runs in the browser and uploads nothing;")
    say("     it runs the newest release, which may save a format this skill does not read yet.")
    say("  2. Choose Open… and the file above.")
    say("  3. Fine-tune it: names and definitions, the hierarchy, the relationships and their rules, the notation,")
    say("     the taxonomy and the viewpoints. The Checks tab shows what needs attention as you go.")
    say(f"  4. Choose Save project. The browser saves {saved_name} into its downloads folder, and adds a number")
    say("     to the name when a file of that name is there already.")
    say("  5. Say where the saved file is.")
    if worth:
        say()
        say("Worth a look in the studio (the studio lists these too):")
        for f in worth[: NOTES_SHOWN if not args.all else None]:
            say(checks.line(f))
        if len(worth) > NOTES_SHOWN and not args.all:
            say(f"  … {len(worth) - NOTES_SHOWN} more (--all lists them)")
    say()
    if series_note(report):
        say(series_note(report))
    say("For the agent: do not change the project file meanwhile. When the saved file comes back:")
    say(f"  la-metamodel pickup <saved file> {path}")
    return OK


def cmd_diff(args) -> int:
    before, _ = proj.load(require_file(args.before))
    after, _ = proj.load(require_file(args.after))
    # Without fetching la-studio for it: diff works without the studio.
    result = compare.compare(before, after, base_looks(after, npx=False))
    if args.json:
        emit_json(result)
    else:
        n = compare.count(result)
        say(f"{n} change{'s' if n != 1 else ''} from {args.before} to {args.after}" + (":" if n else "."))
        sys.stdout.write(compare.text(result))
    return OK


def cmd_pickup(args) -> int:
    saved = require_file(args.saved)
    target = require_file(args.project)
    if saved.resolve() == target.resolve():
        raise Refused(f"{saved} is the project file itself: compare it with the version handed over (git diff, or "
                      "la-metamodel diff with the copy kept at hand-over), then la-metamodel format it and check it.")
    mine, _ = proj.load(target)
    theirs, _ = proj.load(saved)
    a, b = proj.normalize(mine), proj.normalize(theirs)
    if (a["meta"]["slug"], a["meta"]["name"]) != (b["meta"]["slug"], b["meta"]["name"]) and not args.force:
        raise Refused(f"{saved} is another metamodel ({b['meta']['title']}, slug {b['meta']['slug']}) than "
                      f"{target} ({a['meta']['title']}, slug {a['meta']['slug']}). Give --force if the person "
                      "renamed it on purpose.")
    result = compare.compare(mine, theirs, base_looks(theirs))
    n = compare.count(result)
    say(f"The person's version, {saved}: {n} change{'s' if n != 1 else ''}" + (":" if n else "."))
    sys.stdout.write(compare.text(result))
    if args.dry_run:
        say("Dry run: nothing written.")
        return OK
    proj.write(target, b)
    say(f"Wrote it to {target}.")
    say()
    report = check_project(target)
    print_findings(report["findings"], args.all)
    if not report["ok"]:
        say("It has errors to fix before it is generated.")
        return FAILED
    say("Next: carry on from this version; never undo what the person changed without asking.")
    return OK


# ------------------------------------------------------------------ generate, import


def cmd_generate(args) -> int:
    path = require_file(args.project)
    data, _ = proj.load(path)
    project = proj.normalize(data)
    command, _ = studio.require()
    findings, _ = studio.lint(command, path)
    errors = [f for f in findings if f["level"] == "error"]
    if errors:
        say(f"Not generated: {len(errors)} errors.")
        for f in errors:
            say(checks.line(f))
        return FAILED
    out = Path(args.out)
    if out.exists() and not out.is_dir():
        raise Refused(f"{out} is a file, not a directory")
    names = proj.file_names(project)
    if out.is_dir() and not args.force:
        readme = out / names["readme"]
        if readme.is_file():
            first = readme.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
            if not GENERATED_README.match(first):
                raise Refused(f"{readme} is not one the studio wrote, and generating would replace it. Choose "
                              "another --out, or give --force.")
        copy_of_project = out / names["project"]
        if copy_of_project.is_file() and copy_of_project.resolve() != path.resolve():
            other, _ = proj.load(copy_of_project)
            if proj.normalize(other) != project:
                raise Refused(f"{copy_of_project} holds another version of the project, and generating would "
                              "replace it with this one. Compare them (`la-metamodel diff`); if it is only an "
                              "earlier version, as when generating again after a change, give --force.")
    files, errors = studio.generate(command, path, out)
    for f in files:
        say(f)
    if errors:
        for line in errors:
            say(f"  error {line}")
        return FAILED
    say(f"Wrote {len(files)} files to {out}. Load them in la-gram by uploading every document, the manifest "
        f"({names['manifest']}) last; their README.md says how to publish them.")
    base = project["meta"]["baseIri"]
    if checks.noted_placeholder(findings + checks.placement(project)):
        say(f"note: the base IRI {base} is a placeholder. Every type's IRI is under it, so models made with these "
            "documents refer to it, and move when the real one is set. Fine for a trial; set it before publishing.")
    return OK


def cmd_import(args) -> int:
    for f in args.files:
        require_file(f)
    out = Path(args.out)
    if out.exists() and not args.force:
        raise Refused(f"{out} exists. Choose another --out, or give --force.")
    command, _ = studio.require()
    data, report = studio.imported_project(command, args.files)
    project = proj.normalize(data)
    out.parent.mkdir(parents=True, exist_ok=True)
    proj.write(out, project)
    for line in report:
        say(line)
    say(f"Wrote {out}: {project['meta']['title']}, {describe_counts(proj.counts(project))}.")
    say("Next: `la-metamodel check` it; the importer's lines above say what the project could not hold.")
    return OK


# ------------------------------------------------------------------ arguments


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog=COMMAND, description=__doc__.split("\n\n", 1)[0],
                                  epilog="Exit status: 0 done; 1 errors found, or refused; 2 wrong usage, or "
                                         "la-studio missing.")
    top.add_argument("--version", action="version", version=f"{COMMAND} {__version__}")
    sub = top.add_subparsers(dest="command", metavar="COMMAND")

    p = sub.add_parser("doctor", help="what it runs with: Python, Node.js, la-studio")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=cmd_doctor)

    p = sub.add_parser("new", help="start a project, written as the studio saves one")
    p.add_argument("project", help="the file to write, best named <slug>.studio.json")
    p.add_argument("--title", required=True, help='the metamodel\'s title, e.g. "Data Products"')
    p.add_argument("--name", help="its local name (default: the title in CamelCase)")
    p.add_argument("--slug", help="the stem of its file names (default: from the title)")
    p.add_argument("--prefix", help="its Turtle prefix (default: the title's initials)")
    p.add_argument("--base", help="the base IRI its documents are published under, ending in '/' "
                                  "(default: https://meta.example.org/<slug>/, a placeholder)")
    p.add_argument("--extends", action="append", default=[], choices=sorted(proj.BASES),
                   help="a language it extends, pinned to the version the studio bundles; repeatable")
    p.add_argument("--description")
    p.add_argument("--creator", help="who writes it: a person or a team")
    p.add_argument("--publisher", help="who publishes it: an organisation, or a team of one")
    p.add_argument("--license", help="the licence's IRI, e.g. https://creativecommons.org/licenses/by/4.0/")
    p.add_argument("--force", action="store_true", help="replace an existing file")
    p.set_defaults(run=cmd_new)

    p = sub.add_parser("types", help="the types of a language to extend: names and hierarchy")
    p.add_argument("source", nargs="+", metavar="LANGUAGE|FILE",
                   help=f"{', '.join(sorted(proj.BASES))}, a project (.json), or a language's Turtle documents")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=cmd_types)

    p = sub.add_parser("check", help="the studio's checks and the skill's, and a trial generation")
    p.add_argument("project")
    p.add_argument("--json", action="store_true", help="the report as JSON")
    p.add_argument("--all", action="store_true", help=f"list every info finding (past {NOTES_SHOWN} they are counted)")
    p.add_argument("--no-generate", action="store_true", help="skip the trial generation")
    p.set_defaults(run=cmd_check)

    p = sub.add_parser("format", help="write the file as the studio saves it")
    p.add_argument("project")
    p.add_argument("--check", action="store_true", help="only say whether it is; exit 1 if not")
    p.set_defaults(run=cmd_format)

    p = sub.add_parser("handoff", help="check it, and the steps for the person who fine-tunes it")
    p.add_argument("project")
    p.add_argument("--all", action="store_true", help=f"list every info finding (past {NOTES_SHOWN} they are counted)")
    p.set_defaults(run=cmd_handoff)

    p = sub.add_parser("diff", help="what changed between two versions, item by item")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=cmd_diff)

    p = sub.add_parser("pickup", help="take the version the person saved in place of the project")
    p.add_argument("saved", help="the file the studio saved")
    p.add_argument("project", help="the project file handed over")
    p.add_argument("--dry-run", action="store_true", help="show the changes, write nothing")
    p.add_argument("--force", action="store_true", help="take it although it names another metamodel")
    p.add_argument("--all", action="store_true", help=f"list every info finding (past {NOTES_SHOWN} they are counted)")
    p.set_defaults(run=cmd_pickup)

    p = sub.add_parser("generate", help="the documents: ontology, shapes, taxonomy, viewpoints, notation, manifest")
    p.add_argument("project")
    p.add_argument("--out", required=True, help="the directory to write them to")
    p.add_argument("--force", action="store_true",
                   help="replace a README.md the studio did not write, or the copy of another version of the "
                        "project, such as the one generated before a change")
    p.set_defaults(run=cmd_generate)

    p = sub.add_parser("import", help="a published metamodel's Turtle documents as a project, to change it")
    p.add_argument("files", nargs="+", metavar="FILE.ttl")
    p.add_argument("--out", required=True, help="the project file to write")
    p.add_argument("--force", action="store_true", help="replace an existing file")
    p.set_defaults(run=cmd_import)
    return top


def main(argv=None) -> int:
    top = parser()
    args = top.parse_args(argv)
    if not getattr(args, "run", None):
        top.print_help(sys.stderr)
        return USAGE
    try:
        return args.run(args)
    except Refused as e:
        print(f"{COMMAND}: refused: {e}", file=sys.stderr)
        return FAILED
    except proj.ProjectError as e:
        print(f"{COMMAND}: {e}", file=sys.stderr)
        return FAILED
    except studio.StudioError as e:
        print(f"{COMMAND}: {e}", file=sys.stderr)
        return USAGE
    except KeyboardInterrupt:
        return 130
