"""la-metamodel: the project in the studio's form, the commands, and the round trip through the studio.

The tests marked as needing the studio run `la-studio`: found through LA_STUDIO, or on PATH. They never fetch it
with npx unless LA_STUDIO_NPX=1 is set, and skip without it.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("LA_STUDIO_NPX", "0")

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "linked-archi-metamodel"
SCRIPTS = SKILL / "scripts"
LAUNCHER = SCRIPTS / "la-metamodel"
EXAMPLE = SKILL / "assets" / "examples" / "data-products.studio.json"
sys.path.insert(0, str(SCRIPTS))

from linked_archi_metamodel import __version__, checks, cli, compare, project as proj, studio  # noqa: E402

COMMAND, HOW = studio.resolve()
needs_studio = unittest.skipIf(COMMAND is None, "la-studio is not installed: set LA_STUDIO, or put it on PATH")
DAY = "2026-12-17"


def run_cli(*args, cwd=None):
    """la-metamodel in a process of its own, as an agent runs it."""
    done = subprocess.run([sys.executable, str(LAUNCHER), *map(str, args)], capture_output=True, text=True,
                          cwd=cwd, timeout=600)
    return done.returncode, done.stdout, done.stderr


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def studio_root():
    """The studio's package, for its engine (js/core.js): from LA_STUDIO's script or la-studio's real path."""
    if COMMAND is None:
        return None
    for word in COMMAND:
        path = Path(word)
        if path.name == "cli.js" and path.is_file():
            return path.resolve().parents[1]
    if len(COMMAND) == 1:
        real = Path(os.path.realpath(COMMAND[0]))
        if real.name == "cli.js":
            return real.parents[1]
    return None


def node_engine(script: str, data) -> str:
    """Run `script` with the studio's core.js as `core` and `data` as `input`; returns what it prints."""
    root = studio_root()
    node = shutil.which("node")
    if root is None or node is None:
        raise unittest.SkipTest("the studio's engine is not reachable from la-studio's command")
    code = ("const core = require(process.argv[1]);\n"
            "const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + script)
    done = subprocess.run([node, "-e", code, str(root / "js" / "core.js")], input=json.dumps(data),
                          capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        raise AssertionError(done.stderr)
    return done.stdout


# ------------------------------------------------------------------ the project file


class StudioForm(unittest.TestCase):
    def test_the_blank_project_is_its_own_normal_form(self):
        self.assertEqual(proj.normalize(proj.empty_project(DAY), DAY), proj.empty_project(DAY))

    def test_a_short_draft_is_filled_in_the_studios_order(self):
        draft = {"meta": {"name": "Shop", "title": "Shop"}, "elements": [{"id": "Order", "label": "Order"}]}
        p = proj.normalize(draft, DAY)
        self.assertEqual(list(p), list(proj.empty_project(DAY)))
        self.assertEqual(list(p["meta"]), list(proj.empty_project(DAY)["meta"]))
        self.assertEqual(p["meta"]["created"], DAY)
        self.assertEqual(list(p["elements"][0]), ["id", "label", "altLabels", "definition", "scopeNote", "example",
                                                  "changeNote", "parents", "abstract", "categories", "notation"])
        self.assertEqual(proj.normalize(p, "2030-01-01"), p)

    def test_format_1_is_migrated(self):
        old = {"format": "linked-archi-metamodel-studio/1", "meta": {}, "elements": [],
               "relationships": [{"id": "Uses", "style": {"arrow": "open"}}], "proposalOrder": ["Uses"]}
        p = proj.normalize(old, DAY)
        self.assertNotIn("proposalOrder", p)
        self.assertEqual(p["proposalOrders"][0]["id"], "ProposalOrder")
        self.assertEqual(p["proposalOrders"][0]["members"], ["Uses"])
        self.assertEqual(p["relationships"][0]["style"], {"target": "open"})
        self.assertEqual(p["format"], proj.FORMAT)

    def test_a_newer_format_is_refused(self):
        with self.assertRaisesRegex(proj.ProjectError, "newer Metamodel Studio"):
            proj.parse('{"format": "linked-archi-metamodel-studio/5", "meta": {}, "elements": []}')

    def test_what_is_not_a_project_is_refused(self):
        for text in ("[]", '{"meta": {}}', '{"elements": []}', "not json"):
            with self.subTest(text=text), self.assertRaises(proj.ProjectError):
                proj.parse(text)

    def test_written_as_javascript_writes_it(self):
        self.assertEqual(proj.dumps({"a": 2.0, "b": "é", "c": [], "d": {}}),
                         '{\n  "a": 2,\n  "b": "é",\n  "c": [],\n  "d": {}\n}\n')

    def test_the_example_is_in_the_studios_form(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        self.assertEqual(proj.dumps(proj.normalize(proj.parse(text))), text)

    def test_names(self):
        self.assertEqual(proj.to_local_name("Business Actor"), "BusinessActor")
        self.assertEqual(proj.to_local_name("serves to", lower_first=True), "servesTo")
        self.assertEqual(proj.to_local_name("3 tier"), "_3Tier")
        self.assertEqual(proj.slugify("Data Products"), "data-products")
        self.assertEqual(proj.default_prefix("Data Products"), "dp")
        self.assertEqual(proj.default_prefix("Kubernetes"), "kube")
        self.assertEqual(proj.file_names(example())["project"], "data-products.studio.json")


# ------------------------------------------------------------------ what changed


def renamed(project, list_name, scope, old, new):
    p = copy.deepcopy(project)
    items = p["taxonomy"]["categories"] if list_name == "taxonomy.categories" else p[list_name]
    next(i for i in items if i["id"] == old)["id"] = new
    compare.rename(p, scope, old, new)
    return p


class Changes(unittest.TestCase):
    def test_no_change(self):
        result = compare.compare(example(), example())
        self.assertEqual(compare.count(result), 0)
        self.assertEqual(compare.text(result), "")

    def test_a_rename_is_reported_once(self):
        after = renamed(example(), "elements", "concept", "Dataset", "DataSet")
        self.assertIn("OutputPort|DataSet", after["rules"]["Provision"])
        result = compare.compare(example(), after)
        self.assertEqual(result["lists"]["elements"]["renamed"], [{"from": "Dataset", "to": "DataSet"}])
        self.assertEqual(compare.count(result), 1, compare.text(result))

    def test_a_rename_with_a_new_label_and_definition_is_found_by_its_references(self):
        # In the studio: the id renamed (every reference with it), then the label, predicate and definition.
        after = renamed(example(), "relationships", "concept", "Governance", "Coverage")
        coverage = next(r for r in after["relationships"] if r["id"] == "Coverage")
        coverage.update(label="Coverage", predicate="covers", definition="A data contract covers an output port.")
        result = compare.compare(example(), after)
        self.assertEqual(result["lists"]["relationships"]["renamed"], [{"from": "Governance", "to": "Coverage"}])
        self.assertEqual({c["field"] for c in result["lists"]["relationships"]["changed"]["Coverage"]},
                         {"label", "predicate", "definition"})
        self.assertEqual(compare.count(result), 2, compare.text(result))
        self.assertNotIn("rules", compare.text(result))

    def test_an_item_referred_to_nowhere_and_changed_throughout_is_removed_and_added(self):
        after = example()
        days = next(a for a in after["attributes"] if a["id"] == "retentionDays")
        days.update(id="keptForDays", label="Kept for", definition="How long a record is kept, in days.")
        change = compare.compare(example(), after)["lists"]["attributes"]
        self.assertEqual((change["renamed"], change["added"], change["removed"]), ([], ["keptForDays"], ["retentionDays"]))

    def test_changed_texts_are_shown_in_full(self):
        after = example()
        longer = "A dataset as the port offers it, with every record kept for as long as its retention says, and no longer."
        next(e for e in after["elements"] if e["id"] == "Dataset")["definition"] = longer
        self.assertIn(json.dumps(longer), compare.text(compare.compare(example(), after)))

    def test_a_category_rename_is_reported_once(self):
        after = renamed(example(), "taxonomy.categories", "taxonomy", "Data", "DataAssets")
        result = compare.compare(example(), after)
        self.assertEqual(result["lists"]["taxonomy.categories"]["renamed"], [{"from": "Data", "to": "DataAssets"}])
        self.assertEqual(compare.count(result), 1, compare.text(result))

    def test_fields_rules_and_orders(self):
        after = example()
        product = next(e for e in after["elements"] if e["id"] == "DataProduct")
        product["label"] = "Data product"
        product["notation"]["fill"] = "#cfe3ff"
        after["rules"]["Exposure"].remove("DataProduct|InputPort")
        after["taxonomy"]["diagramGroupOrder"]["members"].reverse()
        after["elements"].append({"id": "SourceSystem", "parents": ["am4:ApplicationComponent"]})
        after["meta"]["title"] = "Data Product Catalogue"
        result = compare.compare(example(), after)
        changed = result["lists"]["elements"]["changed"]["DataProduct"]
        self.assertEqual({c["field"] for c in changed}, {"label", "notation.fill"})
        self.assertEqual(result["lists"]["elements"]["added"], ["SourceSystem"])
        self.assertEqual(result["rules"]["removed"], {"Exposure": ["DataProduct|InputPort"]})
        self.assertTrue(result["taxonomy"][0]["reordered"])
        self.assertEqual(result["meta"][0]["field"], "title")
        text = compare.text(result)
        for expected in ('~ DataProduct: label: "Data Product" -> "Data product"', "+ SourceSystem",
                         "- Exposure: DataProduct|InputPort", "order changed", "~ title:"):
            self.assertIn(expected, text)


# ------------------------------------------------------------------ the skill's own findings


def normalized_example():
    return proj.normalize(example())


class Findings(unittest.TestCase):
    def test_the_example_leaves_no_loose_ends(self):
        self.assertEqual(checks.relationships(normalized_example()), [])

    def test_a_file_not_in_the_studios_form_is_info(self):
        p = normalized_example()
        found = checks.form(p, proj.dumps(p).replace('  "format"', '"format"', 1))
        self.assertEqual([f["level"] for f in found], ["info"])
        self.assertEqual(checks.form(p, proj.dumps(p)), [])

    def test_a_rule_beyond_the_range(self):
        p = normalized_example()
        p["rules"]["Consumption"].append("InputPort|DataContract")
        found = checks.relationships(p)
        self.assertEqual([(f["level"], f["id"]) for f in found], [("info", "Consumption")])
        self.assertIn("beyond its range (OutputPort), e.g. InputPort → DataContract", found[0]["message"])

    def test_a_rule_within_the_range_through_a_subtype(self):
        p = normalized_example()
        exposure = next(r for r in p["relationships"] if r["id"] == "Exposure")
        self.assertEqual(exposure["range"], ["Port"])
        self.assertIn("DataProduct|OutputPort", p["rules"]["Exposure"])
        self.assertEqual(checks.relationships(p), [])

    def test_guidance_naming_another_languages_type_is_not_judged(self):
        p = normalized_example()
        next(r for r in p["relationships"] if r["id"] == "Consumption")["range"] = ["am4:ApplicationInterface"]
        self.assertEqual(checks.relationships(p), [])

    def test_a_predicate_label_left_from_before(self):
        p = normalized_example()
        relationship = next(r for r in p["relationships"] if r["id"] == "Governance")
        relationship.update(predicate="covers", predicateLabel="governs")
        found = checks.relationships(p)
        self.assertEqual([f["id"] for f in found], ["Governance"])
        relationship["predicateLabel"] = "covers the port of"
        self.assertEqual(checks.relationships(p), [])
        self.assertEqual(checks.words("consumesFrom"), {"consumes", "from"})

    def test_a_base_iri_under_a_name_reserved_for_examples(self):
        p = normalized_example()
        p["meta"]["baseIri"] = "https://meta.acme.example/data-products/"
        self.assertTrue(any("reserved for examples" in f["message"] for f in checks.placement(p)))
        p["meta"]["baseIri"] = "https://meta.example.org/data-products/"  # the studio notes this one
        self.assertFalse(any("reserved for examples" in f["message"] for f in checks.placement(p)))
        p["meta"]["baseIri"] = "https://models.acme.com/data-products/"
        self.assertFalse(any("reserved for examples" in f["message"] for f in checks.placement(p)))

    def test_a_languages_version_is_named_once(self):
        self.assertEqual(cli.titled("ArchiMate 4.0", "4.0"), "ArchiMate 4.0")
        self.assertEqual(cli.titled("Data Products", "0.1.0"), "Data Products 0.1.0")
        self.assertEqual(cli.titled("Data Products", ""), "Data Products")


# ------------------------------------------------------------------ the command, without the studio


class Command(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="la-metamodel-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_version_and_usage(self):
        code, out, _ = run_cli("--version")
        self.assertEqual((code, out.strip()), (0, f"la-metamodel {__version__}"))
        self.assertEqual(run_cli()[0], 2)
        self.assertEqual(run_cli("no-such-command")[0], 2)

    def test_new_writes_a_project_in_the_studios_form(self):
        path = self.tmp / "data-products.studio.json"
        code, out, err = run_cli("new", path, "--title", "Data Products", "--extends", "archimate4",
                                 "--creator", "Acme Data Platform Team")
        self.assertEqual(code, 0, err)
        data, text = proj.load(path)
        self.assertEqual(proj.dumps(proj.normalize(data)), text)
        meta = data["meta"]
        self.assertEqual((meta["name"], meta["slug"], meta["prefix"]), ("DataProducts", "data-products", "dp"))
        self.assertEqual(meta["baseIri"], "https://meta.example.org/data-products/")
        self.assertEqual(meta["imports"], [proj.BASES["archimate4"]])
        self.assertEqual(meta["created"], proj.today())
        self.assertNotIn("note:", out)

    def test_new_refuses_to_replace_a_file(self):
        path = self.tmp / "x.studio.json"
        self.assertEqual(run_cli("new", path, "--title", "X")[0], 0)
        code, _, err = run_cli("new", path, "--title", "Y")
        self.assertEqual(code, 1)
        self.assertIn("refused", err)
        self.assertEqual(run_cli("new", path, "--title", "Y", "--force")[0], 0)

    def test_new_refuses_an_identity_the_documents_cannot_have(self):
        for args in (["--prefix", "rdf"], ["--prefix", "9x"], ["--base", "https://example.org/no-slash"],
                     ["--name", "Two words"], ["--slug", "Upper"]):
            with self.subTest(args=args):
                code, _, err = run_cli("new", self.tmp / "bad.studio.json", "--title", "Bad", *args)
                self.assertEqual(code, 1, err)
                self.assertFalse((self.tmp / "bad.studio.json").exists())

    def test_new_notes_a_file_name_the_studio_will_not_save_under(self):
        code, out, _ = run_cli("new", self.tmp / "draft.json", "--title", "Data Products")
        self.assertEqual(code, 0)
        self.assertIn("data-products.studio.json", out)

    def test_format(self):
        path = self.tmp / "draft.studio.json"
        path.write_text(json.dumps({"meta": {"name": "Shop", "created": DAY, "modified": DAY},
                                    "elements": [{"id": "Order"}]}), encoding="utf-8")
        self.assertEqual(run_cli("format", path, "--check")[0], 1)
        self.assertEqual(run_cli("format", path)[0], 0)
        self.assertEqual(run_cli("format", path, "--check")[0], 0)
        self.assertEqual(proj.load(path)[0]["elements"][0]["parents"], [])

    def test_diff(self):
        after = self.tmp / "after.studio.json"
        proj.write(after, renamed(example(), "elements", "concept", "Dataset", "DataSet"))
        code, out, _ = run_cli("diff", EXAMPLE, after)
        self.assertEqual(code, 0)
        self.assertIn("Dataset renamed DataSet", out)
        code, out, _ = run_cli("diff", EXAMPLE, after, "--json")
        self.assertEqual(json.loads(out)["lists"]["elements"]["renamed"], [{"from": "Dataset", "to": "DataSet"}])

    def test_a_missing_file_is_refused(self):
        code, _, err = run_cli("diff", self.tmp / "nope.json", EXAMPLE)
        self.assertEqual(code, 1)
        self.assertIn("no such file", err)


# ------------------------------------------------------------------ with the studio


@needs_studio
class WithTheStudio(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="la-metamodel-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def copy_example(self):
        path = self.tmp / EXAMPLE.name
        shutil.copyfile(EXAMPLE, path)
        return path

    def test_the_example_checks_clean_and_generates(self):
        code, out, err = run_cli("check", EXAMPLE, "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual((report["tally"]["error"], report["tally"]["warning"]), (0, 0), report["findings"])
        self.assertTrue(report["inStudioForm"])
        names = proj.file_names(example())
        self.assertEqual(sorted(report["generated"]), sorted(names.values()))

    def test_errors_fail_the_check(self):
        path = self.tmp / "broken.studio.json"
        broken = example()
        broken["elements"][1]["parents"] = ["NoSuchType"]
        proj.write(path, broken)
        code, out, _ = run_cli("check", path, "--json")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertGreater(report["tally"]["error"], 0)
        self.assertIsNone(report["generated"])
        code, out, _ = run_cli("handoff", path)
        self.assertEqual(code, 1)
        self.assertIn("Not handed over", out)
        self.assertEqual(run_cli("generate", path, "--out", self.tmp / "out")[0], 1)
        self.assertFalse((self.tmp / "out").exists())

    def test_the_skills_own_findings(self):
        path = self.tmp / "own.studio.json"
        p = example()
        p["meta"]["baseIri"] = "https://meta.linked.archi/data-products/"
        p["meta"]["license"] = ""
        proj.write(path, p)
        path.write_text(path.read_text(encoding="utf-8").replace('  "format"', '"format"', 1), encoding="utf-8")
        report = json.loads(run_cli("check", path, "--json", "--no-generate")[1])
        own = [f["message"] for f in report["findings"] if f["source"] == "skill"]
        self.assertTrue(any("not in the form Metamodel Studio saves" in m for m in own), own)
        self.assertEqual({f["level"] for f in report["findings"] if "Metamodel Studio saves" in f["message"]}, {"info"})
        self.assertTrue(any("namespace of Linked.Archi's own languages" in m for m in own), own)
        self.assertTrue(any(m.startswith("No licence") for m in own), own)
        self.assertFalse(report["inStudioForm"])

    def test_handoff_prints_the_persons_steps(self):
        path = self.copy_example()
        code, out, err = run_cli("handoff", path)
        self.assertEqual(code, 0, err)
        for expected in ("Open…", "Save project", "data-products.studio.json", "la-metamodel pickup",
                         studio.HOSTED_PAGE, "The Checks tab", "may save a format this skill does not read yet"):
            self.assertIn(expected, out)

    def test_generate_writes_the_asset_set_and_spares_a_readme_of_ones_own(self):
        out_dir = self.tmp / "metamodel"
        code, out, err = run_cli("generate", EXAMPLE, "--out", out_dir)
        self.assertEqual(code, 0, err)
        names = proj.file_names(example())
        self.assertEqual(sorted(p.name for p in out_dir.iterdir()), sorted(names.values()))
        self.assertEqual(run_cli("generate", EXAMPLE, "--out", out_dir)[0], 0)  # again: its own files
        (out_dir / "README.md").write_text("# Our metamodels\n", encoding="utf-8")
        code, _, err = run_cli("generate", EXAMPLE, "--out", out_dir)
        self.assertEqual(code, 1)
        self.assertIn("README.md", err)
        self.assertEqual((out_dir / "README.md").read_text(encoding="utf-8"), "# Our metamodels\n")

    def test_generate_spares_another_version_of_the_project(self):
        out_dir = self.tmp / "metamodel"
        out_dir.mkdir()
        other = example()
        other["elements"][0]["label"] = "Domain"
        proj.write(out_dir / "data-products.studio.json", other)
        code, _, err = run_cli("generate", EXAMPLE, "--out", out_dir)
        self.assertEqual(code, 1)
        self.assertIn("another version", err)

    def test_import_reads_the_generated_set_back(self):
        out_dir = self.tmp / "metamodel"
        self.assertEqual(run_cli("generate", EXAMPLE, "--out", out_dir)[0], 0)
        target = self.tmp / "imported.studio.json"
        code, _, err = run_cli("import", *sorted(out_dir.glob("*.ttl")), "--out", target)
        self.assertEqual(code, 0, err)
        data, text = proj.load(target)
        self.assertEqual(proj.dumps(proj.normalize(data)), text)
        mine = example()
        for key in ("elements", "relationships", "attributes", "viewpoints"):
            self.assertEqual(sorted(i["id"] for i in data[key]), sorted(i["id"] for i in mine[key]), key)
        self.assertEqual(run_cli("import", *sorted(out_dir.glob("*.ttl")), "--out", target)[0], 1)

    def test_types_lists_names_and_hierarchy_only(self):
        code, out, err = run_cli("types", "archimate4", "--json")
        self.assertEqual(code, 0, err)
        listing = json.loads(out)
        component = next(e for e in listing["elements"] if e["type"] == "am4:ApplicationComponent")
        self.assertEqual(component["label"], "Application Component")
        self.assertEqual(set(component), {"type", "label", "parents", "abstract"})
        self.assertIn("am4:Serving", [r["type"] for r in listing["relationships"]])
        self.assertNotIn("definition", out)
        code, out, _ = run_cli("types", "archimate4")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("ArchiMate 4.0 (am4: "), out.splitlines()[0])
        code, out, _ = run_cli("types", EXAMPLE)
        self.assertEqual(code, 0)
        self.assertIn("dp:OutputPort", out)

    def test_pickup_takes_what_the_person_saved(self):
        path = self.copy_example()
        saved = self.tmp / "saved.studio.json"
        # The person's fine-tuning, made with the studio's own engine and saved as its Save project saves.
        saved.write_text(node_engine("""
            const p = core.normalize(input);
            const ds = p.elements.find((e) => e.id === "Dataset");
            core.renameRef(p, "Dataset", "DataSet", "concept");
            ds.id = "DataSet";
            p.elements.find((e) => e.id === "DataProduct").label = "Data product";
            p.rules.Exposure = p.rules.Exposure.filter((k) => k !== "DataProduct|InputPort");
            process.stdout.write(JSON.stringify(p, null, 2) + "\\n");
        """, example()), encoding="utf-8")
        code, out, err = run_cli("pickup", saved, path, "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("3 changes", out)
        self.assertEqual(path.read_bytes(), EXAMPLE.read_bytes())
        code, out, err = run_cli("pickup", saved, path)
        self.assertEqual(code, 0, err)
        self.assertEqual(path.read_bytes(), saved.read_bytes())
        self.assertIn("Dataset renamed DataSet", out)

    def test_pickup_refuses_another_metamodel(self):
        path = self.copy_example()
        other = self.tmp / "other.studio.json"
        o = example()
        o["meta"]["slug"] = "something-else"
        proj.write(other, o)
        code, _, err = run_cli("pickup", other, path)
        self.assertEqual(code, 1)
        self.assertIn("another metamodel", err)
        self.assertEqual(run_cli("pickup", path, path)[0], 1)

    def test_normalize_is_the_studios(self):
        """Python's normalize and dumps give what the studio's own give, for what a project file holds."""
        with_forms = example()
        with_forms["forms"] = {"groups": [{"id": "Main", "label": "Main"}],
                               "nodes": [{"id": "PortForm", "targetClasses": ["dp:OutputPort"],
                                          "fields": [{"label": "Classification"}]}, {"fields": "none"}]}
        inputs = {
            "the example": example(),
            "a short draft": {"meta": {"name": "Shop", "created": DAY, "modified": DAY, "assets": {"shapes": False}},
                              "elements": [{"id": "Order"}], "relationships": [{"id": "Uses"}],
                              "taxonomy": {"categories": [{"id": "A"}], "paletteGrouping": {"members": "x"}},
                              "rules": [], "extra": {"kept": True}},
            "format 1": {"format": "linked-archi-metamodel-studio/1",
                         "meta": {"created": DAY, "modified": DAY, "imports": "x"}, "elements": [],
                         "relationships": [{"id": "Uses", "style": {"arrow": "open", "target": "filled"}},
                                           {"id": "Has", "style": {"arrow": "circle"}}],
                         "proposalOrder": ["Uses"]},
            "forms": with_forms,
            "the cloud platform template": studio.template(COMMAND, "cloudplatform"),
            "the ArchiMate 4.0 template": studio.template(COMMAND, "archimate4"),
        }
        normalize = "process.stdout.write(JSON.stringify(core.normalize(input), null, 2) + '\\n');"
        for name, data in inputs.items():
            with self.subTest(name):
                self.assertEqual(proj.dumps(proj.normalize(copy.deepcopy(data))), node_engine(normalize, data))

    def test_the_studio_keeps_what_the_skill_writes(self):
        """Where a file holds what the studio would make garbage of, the skill writes what the studio keeps."""
        odd = {"meta": {"name": "Odd", "created": DAY, "modified": DAY, "assets": "x"}, "elements": [],
               "relationships": [{"id": "Uses", "style": "dashed"}], "taxonomy": "x"}
        written = proj.dumps(proj.normalize(odd))
        normalize = "process.stdout.write(JSON.stringify(core.normalize(input), null, 2) + '\\n');"
        self.assertEqual(node_engine(normalize, json.loads(written)), written)
        with self.assertRaises(proj.ProjectError):
            proj.normalize({"meta": {}, "elements": ["not an element"]})


if __name__ == "__main__":
    unittest.main()
