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
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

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


def named_forms(port, output, classification):
    """Forms that name each of three concepts as the page lets a field name it: by id, by CURIE and by IRI."""
    onto = "https://meta.example.org/data-products/onto#"
    return {"groups": [], "nodes": [
        {"id": "ProductForm", "targetClasses": ["dp:DataProduct"], "fields": [
            {"path": "exposes", "class": f"dp:{port}", "minCount": 1},
            {"path": onto + classification, "datatype": "xsd:string"}]},
        {"id": "PortForm", "targetClasses": [port, f"dp:{output}"], "fields": [
            {"path": classification, "datatype": "xsd:string"},
            {"path": "exposes", "class": port}]}]}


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
        for expected in ('~ DataProduct: label: "Data Product" -> "Data product"',
                         "+ SourceSystem: a kind of am4:ApplicationComponent",
                         "- Exposure: DataProduct|InputPort", "order changed", "~ title:"):
            self.assertIn(expected, text)

    def test_an_added_item_is_shown_in_a_line(self):
        after = example()
        after["attributes"].append({"id": "steward", "label": "Steward", "domain": ["DataProduct"], "required": True})
        after["relationships"].append({"id": "Feeding", "predicate": "feeds", "domain": ["OutputPort"],
                                       "range": ["InputPort"], "parent": "am4:Flow"})
        after["attributes"].append({"id": "tags", "datatype": "xsd:string", "multiple": True})
        after["taxonomy"]["categories"].append({"id": "Stewardship", "parent": "Organisation"})
        after["viewpoints"].append({"id": "StewardView", "concepts": ["DataProduct", "DataDomain"]})
        after["meta"]["imports"].append({"prefix": "bpmn", "namespace": "https://example.org/bpmn#"})
        text = compare.text(compare.compare(example(), after))
        for expected in ('+ steward: "Steward"; xsd:string; required; single; on DataProduct',
                         "+ Feeding: feeds; OutputPort → InputPort; a kind of am4:Flow",
                         "+ tags: xsd:string; optional; repeatable", "+ Stewardship: under Organisation",
                         "+ StewardView: shows DataProduct, DataDomain", "+ bpmn: https://example.org/bpmn#"):
            self.assertIn(expected, text)

    def test_forms_are_shown_whole(self):
        with_form = example()
        with_form["forms"] = {"groups": [], "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"],
                                                       "fields": [{"path": "exposes", "class": "Port", "minCount": 1}]}]}
        result = compare.compare(example(), with_form)
        self.assertEqual(result["forms"]["added"], {"ProductForm": "targets DataProduct: exposes → Port 1..*"})
        self.assertEqual(compare.count(result), 1)
        self.assertIn("+ ProductForm: targets DataProduct: exposes → Port 1..*", compare.text(result))
        result = compare.compare(with_form, example())
        self.assertEqual((result["forms"]["removed"], compare.count(result)), (["ProductForm"], 1))
        self.assertIn("- ProductForm", compare.text(result))
        # The page's new field starts with xsd:string and a maximum of 1: both show when left beside a value class.
        changed = copy.deepcopy(with_form)
        changed["forms"]["nodes"][0]["fields"][0].update(datatype="xsd:string", maxCount=1)
        result = compare.compare(with_form, changed)
        self.assertEqual(result["forms"]["changed"]["ProductForm"]["after"],
                         "targets DataProduct: exposes → Port, xsd:string 1..1")
        # What else the page edits of a field shows too: its group, order and label, and a nested form.
        grouped = copy.deepcopy(with_form)
        grouped["forms"]["groups"] = [{"id": "Interface", "labels": {"en": "Interface"}, "order": 1}]
        grouped["forms"]["nodes"][0]["fields"][0].update(group="Interface", order=2, names={"en": "Ports"})
        grouped["forms"]["nodes"][0]["fields"].append({"path": "exposes", "node": "PortForm"})
        result = compare.compare(with_form, grouped)
        self.assertEqual(result["forms"]["changed"]["ProductForm"]["after"],
                         'targets DataProduct: exposes → Port 1..* (group Interface, order 2, named "Ports"); '
                         "exposes → form PortForm")
        self.assertEqual(compare.count(result), 2, compare.text(result))  # the form and the group
        self.assertIn("+ field group Interface", compare.text(result))

    def test_a_form_value_set_and_cleared_is_no_change(self):
        before = example()
        before["forms"] = {"groups": [], "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"],
                                                    "fields": [{"path": "exposes", "class": "Port", "minCount": 1}]}]}
        after = copy.deepcopy(before)
        # What the page leaves: "None" chosen in a select, a label cleared, a text emptied.
        after["forms"]["nodes"][0]["fields"][0].update(group="", names={}, node="", datatype="")
        self.assertEqual(compare.count(compare.compare(before, after)), 0)

    def test_a_rename_found_by_a_form_that_names_it(self):
        before = example()
        before["elements"].append({"id": "Gateway", "label": "Gateway", "definition": "Where requests come in.",
                                   "parents": ["am4:ApplicationInterface"]})
        before["forms"] = {"groups": [], "nodes": [{"id": "GatewayForm", "targetClasses": ["Gateway"], "fields": []}]}
        after = copy.deepcopy(before)
        after["elements"][-1].update(id="Portal", label="Portal", definition="The door to the platform.",
                                     parents=["am4:ApplicationComponent"])
        after["forms"]["nodes"][0]["targetClasses"] = ["Portal"]
        result = compare.compare(before, after)
        self.assertEqual(result["lists"]["elements"]["renamed"], [{"from": "Gateway", "to": "Portal"}])

    def test_a_rename_is_not_reported_again_in_the_forms(self):
        before = example()
        before["forms"] = named_forms("Port", "OutputPort", "classification")
        after = renamed(renamed(renamed(example(), "elements", "concept", "Port", "Endpoint"),
                                "elements", "concept", "OutputPort", "Outlet"),
                        "attributes", "concept", "classification", "sensitivity")
        # The studio's renameRef renames them in the forms too, each name as written (updateFormConcepts).
        after["forms"] = named_forms("Endpoint", "Outlet", "sensitivity")
        result = compare.compare(before, after)
        self.assertEqual(result["forms"]["changed"], {})
        self.assertEqual(compare.count(result), 3, compare.text(result))  # the three renames


class LooseEnds(unittest.TestCase):
    def test_texts_that_still_use_a_name_that_went(self):
        before = example()
        before["attributes"].append({"id": "awaited", "label": "Awaited", "domain": ["DataContract"]})
        before["elements"].append({"id": "StewardGuild", "label": "Steward Guild", "parents": ["am4:BusinessActor"],
                                   "definition": "The guilds that keep data products."})
        product = next(e for e in before["elements"] if e["id"] == "DataProduct")
        product.update(definition="A product a steward guild keeps, whose contract may be awaited.",
                       changeNote="Kept by a steward guild.")
        # In the studio: the guild renamed Crew, every reference with it, and its label; the attribute removed.
        after = renamed(before, "elements", "concept", "StewardGuild", "Crew")
        next(e for e in after["elements"] if e["id"] == "Crew")["label"] = "Crew"
        after["attributes"] = [a for a in after["attributes"] if a["id"] != "awaited"]
        result = compare.compare(before, after)
        found = {t["name"]: t["places"] for t in result["looseEnds"]["texts"]}
        self.assertEqual(found, {"awaited": ["DataProduct.definition"],
                                 "steward": ["DataProduct.definition"],
                                 "guild": ["DataProduct.definition", "Crew.definition"]})  # "guilds" too
        self.assertIn('to look at (what the changes may have left behind)\n  ? "guild"', compare.text(result))
        self.assertIn('  ? "awaited" (awaited, removed from attributes) is still in DataProduct.definition',
                      compare.text(result))
        self.assertEqual(compare.count(result), 3, compare.text(result))  # the rename, the label, the removal

    def test_a_name_still_in_a_label_is_no_loose_end(self):
        after = example()
        after["elements"] = [e for e in after["elements"] if e["id"] != "Port"]  # "output port" is still right
        self.assertEqual(compare.compare(example(), after)["looseEnds"]["texts"], [])

    def test_a_word_a_label_lost_while_the_id_kept_it(self):
        # In the studio's page the label is a field of its own: the id stays Dataset.
        after = example()
        next(e for e in after["elements"] if e["id"] == "Dataset")["label"] = "Table"
        found = {t["name"]: t["places"] for t in compare.compare(example(), after)["looseEnds"]["texts"]}
        self.assertEqual(found, {"dataset": ["meta.description", "Provision.definition", "updateFrequency.definition",
                                             "retentionDays.definition", "ContractViewpoint.definition"]})

    def test_every_kind_of_name_that_went(self):
        def ends(before, after):
            return {t["name"]: t["places"] for t in compare.compare(before, after)["looseEnds"]["texts"]}

        before = example()
        before["meta"]["description"] += " Stewards keep them."
        before["taxonomy"]["label"] = "Data Products and Stewards"
        before["elements"] += [{"id": "Steward", "parents": ["am4:BusinessRole"]},
                               {"id": "DataPolicy", "label": "Data Policy", "parents": ["am4:Principle"]},
                               {"id": "Batch", "parents": ["am4:DataObject"]}]
        product = next(e for e in before["elements"] if e["id"] == "DataProduct")
        product["definition"] = "Data a domain builds under its data policies, and offers as a product in batches."
        contract = next(e for e in before["elements"] if e["id"] == "DataContract")
        contract["definition"] = "What a data product promises about an output port, which it governs."
        classification = next(a for a in before["attributes"] if a["id"] == "classification")
        classification["definition"] = "Who may read the data an output port serves: anyone, staff, or few."
        # A removed type, by its id alone; a plural in -ies; a word a predicate lost.
        after = copy.deepcopy(before)
        after["elements"] = [e for e in after["elements"] if e["id"] not in ("Steward", "DataPolicy", "Batch")]
        next(r for r in after["relationships"] if r["id"] == "Governance")["predicate"] = "covers"
        self.assertEqual(ends(before, after), {
            "steward": ["meta.description", "taxonomy.label"],
            "data policy": ["DataProduct.definition"],
            "batch": ["DataProduct.definition"],
            "governs": ["meta.description", "DataContract.definition", "ContractViewpoint.definition"],  # "govern"
        })
        # A removed relationship's predicate; a value removed.
        contract["definition"] = contract["definition"].replace("which it governs", "which it governs; confidential")
        after = copy.deepcopy(before)
        after["relationships"] = [r for r in after["relationships"] if r["id"] != "Governance"]
        del after["rules"]["Governance"]
        next(a for a in after["attributes"] if a["id"] == "classification")["values"].remove("confidential")
        self.assertEqual(ends(before, after), {
            "governs": ["meta.description", "DataContract.definition", "ContractViewpoint.definition"],
            "confidential": ["DataContract.definition"]})
        # A renamed id alone: its label is empty, so the words the id lost went.
        after = renamed(before, "elements", "concept", "Steward", "Keeper")
        self.assertEqual(ends(before, after), {"steward": ["meta.description", "taxonomy.label"]})

    def test_what_is_no_name_that_went(self):
        before = example()
        ownership = next(r for r in before["relationships"] if r["id"] == "Ownership")
        ownership["predicate"] = "hasProduct"
        next(e for e in before["elements"] if e["id"] == "DataProduct")["definition"] += " It has one owner."
        before["elements"].append({"id": "Asset", "label": "IT Asset", "parents": ["am4:Equipment"]})
        after = copy.deepcopy(before)
        next(r for r in after["relationships"] if r["id"] == "Ownership")["predicate"] = "owns"  # "has" is no name
        after["elements"][-1]["label"] = "Asset"  # nor is a word of two letters
        # A value in other capitals is the same value: no text and no definition to change.
        definition = "Who may read the data an output port serves: public, internal or confidential."
        next(a for a in before["attributes"] if a["id"] == "classification")["definition"] = definition
        classification = next(a for a in after["attributes"] if a["id"] == "classification")
        classification.update(definition=definition, values=[v.capitalize() for v in classification["values"]])
        self.assertEqual(compare.compare(before, after)["looseEnds"], {"texts": [], "items": []})

    def test_values_that_differ_by_a_sign(self):
        before = example()
        before["attributes"].append({"id": "freshness", "values": ["<1h", "<1d", ">1d"],
                                     "definition": "How old a dataset's newest record may be: <1h, <1d or >1d."})
        after = copy.deepcopy(before)
        after["attributes"][-1]["values"].remove(">1d")
        self.assertEqual(compare.compare(before, after)["looseEnds"]["items"],
                         [{"id": "freshness", "text": "its values changed, its definition did not"}])
        # Respelt with a sign, a value is another value, but the texts that name it by its words are still right.
        before["attributes"].append({"id": "tier", "values": ["Tier 1", "Tier 2"], "definition": "Tier 1 or tier 2."})
        after = copy.deepcopy(before)
        after["attributes"][-1]["values"][0] = "Tier-1"
        self.assertEqual(compare.compare(before, after)["looseEnds"],
                         {"texts": [], "items": [{"id": "tier", "text": "its values changed, its definition did not"}]})

    def test_a_line_that_did_not_follow_its_parent(self):
        looks = {"am4:Flow": {"line": "dashed", "source": "none", "target": "filled"},
                 "am4:Association": {"line": "solid", "source": "none", "target": "none"}}

        def items(parent, given=looks):
            after = example()
            next(r for r in after["relationships"] if r["id"] == "Consumption")["parent"] = parent
            return compare.compare(example(), after, given)["looseEnds"]["items"]

        # Consumption is drawn dashed with a filled target end already: as ArchiMate 4.0's Flow, or Exposure.
        self.assertEqual(items("am4:Flow"), [])
        self.assertEqual(items("am4:Flow", {}), [{"id": "Consumption", "text": "its parent changed (none -> am4:Flow), "
                                                                              "its line and ends did not"}])
        self.assertEqual(items("am4:Association"),
                         [{"id": "Consumption", "text": "its parent changed (none -> am4:Association), its line and "
                                                        "ends did not: am4:Association is drawn solid, source end "
                                                        "none, target end none"}])
        exposure = next(r for r in example()["relationships"] if r["id"] == "Exposure")
        self.assertIn(f"Exposure is drawn {exposure['style']['line']}", items("Exposure")[0]["text"])

    def test_a_parent_changed_without_the_line_and_values_without_the_definition(self):
        after = example()
        consumption = next(r for r in after["relationships"] if r["id"] == "Consumption")
        consumption["parent"] = "am4:Association"
        consumption["style"]["stroke"] = "#000000"  # its colour is no part of its look
        classification = next(a for a in after["attributes"] if a["id"] == "classification")
        classification["values"].append("secret")
        items = compare.compare(example(), after)["looseEnds"]["items"]
        self.assertEqual([i["id"] for i in items], ["Consumption", "classification"])
        self.assertEqual(items[0]["text"], "its parent changed (none -> am4:Association), its line and ends did not")
        consumption["style"].update(line="solid", target="none")  # drawn as ArchiMate 4.0 draws an association
        classification["definition"] = "Who may read the data an output port serves; secret data, almost nobody."
        self.assertEqual(compare.compare(example(), after)["looseEnds"]["items"], [])
        reordered = example()  # values in another order need no new definition
        next(a for a in reordered["attributes"] if a["id"] == "classification")["values"].reverse()
        self.assertEqual(compare.compare(example(), reordered)["looseEnds"], {"texts": [], "items": []})
        # A parent removed: a line drawn as a composition's is left on a relationship that is none.
        after = example()
        next(r for r in after["relationships"] if r["id"] == "Exposure")["parent"] = ""
        self.assertEqual(compare.compare(example(), after)["looseEnds"]["items"],
                         [{"id": "Exposure", "text": "its parent changed (am4:Composition -> none), its line and ends "
                                                     "did not"}])


    def test_names_in_any_script(self):
        self.assertEqual(checks.spoken("DomaineMétier"), "domaine métier")
        self.assertEqual(checks.spoken(unicodedata.normalize("NFD", "Sécurité")), "sécurité")  # composed as one
        self.assertEqual(checks.spoken("İşlem"), checks.spoken("işlem"))
        self.assertNotEqual(checks.spoken("नीति"), checks.spoken("नेता"))  # a vowel sign belongs to its word
        before = example()
        before["meta"]["description"] += " Each Größe is kept, and each domaine métier. नेता तय करता है। Her işlem."
        before["elements"] += [{"id": "DomaineMetier", "label": "Domaine métier", "parents": ["am4:Grouping"]},
                               {"id": "Niti", "label": "नीति", "parents": ["am4:Principle"]},
                               {"id": "Islem", "label": "İşlem", "parents": ["am4:BusinessProcess"]}]
        before["attributes"].append({"id": "Grusse", "label": "Grüße", "datatype": "xsd:string"})
        after = copy.deepcopy(before)
        after["elements"] = [e for e in after["elements"] if e["id"] not in ("DomaineMetier", "Niti", "Islem")]
        after["attributes"] = [a for a in after["attributes"] if a["id"] != "Grusse"]
        found = compare.compare(before, after)["looseEnds"]["texts"]
        self.assertEqual([(t["name"], t["places"]) for t in found],
                         [("domaine métier", ["meta.description"]), ("işlem", ["meta.description"])])

    def test_what_keeps_a_name_and_what_a_plural_is(self):
        def ends(before, after):
            return {t["name"]: t["places"] for t in compare.compare(before, after)["looseEnds"]["texts"]}

        before = example()
        before["meta"]["description"] += " A steward and a dock govern it, under one policy. It is not for sale."
        before["elements"] += [{"id": "Steward", "parents": ["am4:BusinessRole"]},
                               {"id": "Owner", "label": "Data Steward", "parents": ["am4:BusinessRole"]},
                               {"id": "Govern", "parents": ["am4:BusinessProcess"]},
                               {"id": "Dock", "parents": ["am4:Node"]},
                               {"id": "Registry", "label": "Docks Registry", "parents": ["am4:Node"]},
                               {"id": "PolicySet", "label": "Data Policies", "parents": ["am4:Principle"]},
                               {"id": "ReleaseNotes", "label": "Release Notes", "parents": ["am4:Representation"]}]
        after = copy.deepcopy(before)
        # Kept by a label alone, by a predicate alone (governs), and by a plural in a label (docks).
        after["elements"] = [e for e in after["elements"] if e["id"] not in ("Steward", "Govern", "Dock")]
        self.assertEqual(ends(before, after), {})
        # A plural lost, its singular in a text; "notes" lost, and "not" is no form of it.
        labels = {e["id"]: e for e in after["elements"]}
        labels["PolicySet"]["label"], labels["ReleaseNotes"]["label"] = "Data Rules", "Changelog"
        self.assertEqual(ends(before, after), {"policies": ["meta.description"]})
        self.assertEqual(compare._variants("notes"), {"note", "notes", "noteses", "notess"})
        self.assertIn("batch", compare._variants("batches"))
        self.assertNotIn("sit", compare._variants("sites"))  # -es is a plural ending after s, x, z, ch and sh only
        self.assertNotIn("will", compare._variants("wills"))  # nor is a small word a form of a name


# ------------------------------------------------------------------ the skill's own findings


def normalized_example():
    return proj.normalize(example())


class Findings(unittest.TestCase):
    def test_the_example_leaves_no_loose_ends(self):
        p = normalized_example()
        self.assertEqual(checks.relationships(p) + checks.forms(p) + checks.letters(p), [])

    def test_a_file_not_in_the_studios_form_is_info(self):
        p = normalized_example()
        found = checks.form(p, proj.dumps(p).replace('  "format"', '"format"', 1))
        self.assertEqual([f["level"] for f in found], ["info"])
        self.assertEqual(checks.form(p, proj.dumps(p)), [])

    def test_a_file_without_its_final_line_break_counts_it(self):
        p = normalized_example()
        self.assertIn("(1 line(s) differ)", checks.form(p, proj.dumps(p).rstrip("\n"))[0]["message"])

    def test_a_form_field_whose_values_cannot_be_what_its_property_holds(self):
        p = normalized_example()
        onto = proj.concept_namespace(p)
        p["forms"] = {"groups": [], "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"], "fields": [
            {"path": "exposes", "datatype": "xsd:string", "maxCount": 1},    # the page's new field, its path set
            {"path": "dp:exposes", "datatype": "xsd:string"},                # by CURIE
            {"path": onto + "exposes", "datatype": "xsd:string"},            # by IRI
            {"path": "exposes", "class": "Port", "minCount": 1},             # right
            {"path": "exposes", "class": "Port", "datatype": "xsd:string"},  # the studio's own checks report this
            {"path": "dp:classification", "class": "DataProduct"},           # a value class on an attribute
            {"path": "classification", "node": "PortForm"},                  # a nested form on an attribute
            {"path": "classification", "datatype": "xsd:string"},            # right
            {"path": "retentionDays", "datatype": "xsd:string"},             # the page's default, left
            {"path": "retentionDays", "datatype": "http://www.w3.org/2001/XMLSchema#integer"},  # right
        ]}]}
        found = checks.forms(p)
        self.assertEqual([(f["level"], f["tab"], f["id"]) for f in found], [("warning", "forms", "ProductForm")] * 6)
        for f, path in zip(found[:3], ("exposes", "dp:exposes", onto + "exposes")):
            self.assertIn(f"{path} is the predicate of Exposure, whose values are elements", f["message"])
        self.assertIn("dp:classification is an attribute, whose values are literals", found[3]["message"])
        self.assertIn("classification is an attribute, whose values are literals", found[4]["message"])
        self.assertIn("retentionDays is an attribute of xsd:integer", found[5]["message"])

    def test_letters_that_tell_two_relationships_apart_no_longer(self):
        p = normalized_example()
        archimate = {"am4": {"o": "Association", "c": "Composition"}}
        self.assertEqual(checks.letters(p, archimate), [])
        letter = {r["id"]: r for r in p["relationships"]}
        letter["Exposure"]["notation"] = "x"
        letter["Consumption"]["notation"] = "c"
        letter["Governance"]["notation"] = "x"
        found = checks.letters(p, archimate)
        self.assertEqual([(f["id"], f["level"]) for f in found], [("Consumption", "info"), ("Governance", "info")])
        self.assertIn('"c", as am4:Composition has', found[0]["message"])
        self.assertIn("(am4: uses c, o)", found[0]["message"])
        self.assertIn('"x", as Exposure has', found[1]["message"])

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
        relationship.update(predicate=["covers"], predicateLabel="covers")  # nothing to compare a label with
        self.assertEqual(checks.relationships(p), [])
        relationship.update(predicate="covers", predicateLabel={"en": "covers"})
        self.assertEqual([f["message"][:47] for f in checks.relationships(p)],
                         ["The predicate label of Governance is not a text"])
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


    def test_a_file_the_studio_would_not_write_stops_nothing(self):
        # Hand edits the studio's lint passes, each alone but the list datatype, which stops lint itself: they are
        # compared and checked as they are, and nothing fails.
        odd = example()
        relationship = {r["id"]: r for r in odd["relationships"]}
        relationship["Governance"]["predicate"] = ["governs"]
        relationship["Consumption"]["notation"] = ["c"]
        odd["meta"]["imports"].append({"prefix": "bpmn", "namespace": "https://meta.example.org/bpmn/onto#"})
        relationship["Ownership"]["parent"] = ["bpmn:Association"]  # in a language nothing checks
        odd["elements"][0]["parents"].append("bpmn:Lane")
        attribute = {a["id"]: a for a in odd["attributes"]}
        attribute["classification"]["values"] = 5
        attribute["updateFrequency"]["values"] = [{"value": "daily"}]
        odd["attributes"].append({"id": "tags", "datatype": ["xsd:string"], "values": [7, None]})
        odd["forms"] = {"groups": [], "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"],
                                                 "fields": [{"path": ["exposes"], "datatype": "xsd:string"}]}]}
        for before, after in ((example(), odd), (odd, example())):
            result = compare.compare(before, after)
            self.assertGreater(compare.count(result), 0)
            self.assertTrue(compare.text(result))
        found = checks.own(proj.normalize(odd), json.dumps(odd), {"am4": {"c": "Composition"}})
        self.assertTrue(any(f["message"].startswith("Not checked: bpmn:Lane. ") for f in found), found)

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

    def test_diff_fetches_no_studio_for_the_lines(self):
        with mock.patch.object(studio, "resolve", return_value=(["/nowhere/npx", "--yes", "x"], "npx")), \
                mock.patch.object(studio, "run", side_effect=AssertionError("la-studio was run")):
            self.assertEqual(cli.base_looks(example(), npx=False), {})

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

    def test_the_examples_letters_are_not_archimates(self):
        letters = cli.base_letters(COMMAND, normalized_example())
        self.assertEqual(letters["am4"]["c"], "Composition")
        self.assertEqual(checks.letters(normalized_example(), letters), [])
        # Through `check`, which reads them from the studio's template.
        path = self.tmp / "letters.studio.json"
        p = example()
        next(r for r in p["relationships"] if r["id"] == "Consumption")["notation"] = "c"
        proj.write(path, p)
        code, out, err = run_cli("check", path, "--json", "--no-generate")
        self.assertEqual(code, 0, err)
        found = [f for f in json.loads(out)["findings"] if f["source"] == "skill"]
        self.assertEqual([(f["level"], f["id"]) for f in found], [("info", "Consumption")])
        self.assertIn('"c", as am4:Composition has', found[0]["message"])

    def test_a_new_parents_line_is_read_from_the_studio(self):
        looks = cli.base_looks(example())
        self.assertEqual(looks["am4:Flow"], {"line": "dashed", "source": "none", "target": "filled"})
        path, saved = self.copy_example(), self.tmp / "saved.studio.json"
        theirs = example()
        next(r for r in theirs["relationships"] if r["id"] == "Consumption")["parent"] = "am4:Association"
        proj.write(saved, theirs)
        code, out, err = run_cli("diff", path, saved)
        self.assertEqual(code, 0, err)
        self.assertIn("? Consumption: its parent changed (none -> am4:Association), its line and ends did not: "
                      "am4:Association is drawn solid, source end none, target end none", out)

    def test_the_studios_rename_is_reported_once(self):
        # The page renames the references, forms included, then the item (js/app.js, renameRef).
        before = example()
        before["forms"] = named_forms("Port", "OutputPort", "classification")
        after = json.loads(node_engine(
            "const p = core.normalize(input);\n"
            "for (const [list, from, to] of [['elements', 'Port', 'Endpoint'], ['elements', 'OutputPort', 'Outlet'], "
            "['attributes', 'classification', 'sensitivity']]) {\n"
            "  core.renameRef(p, from, to, 'concept');\n"
            "  p[list].find((x) => x.id === from).id = to;\n"
            "}\n"
            "process.stdout.write(JSON.stringify(p));", before))
        self.assertEqual(after["forms"], named_forms("Endpoint", "Outlet", "sensitivity"))
        result = compare.compare(before, after)
        self.assertEqual(result["forms"]["changed"], {})
        self.assertEqual(compare.count(result), 3, compare.text(result))  # the three renames

    def test_a_form_is_checked(self):
        path = self.tmp / "forms.studio.json"
        p = example()
        # The example of project-format.md.
        p["forms"] = {"groups": [{"id": "Interface", "labels": {"en": "Interface"}, "order": 1}],
                      "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"],
                                 "fields": [{"path": "exposes", "class": "Port", "minCount": 1, "group": "Interface"}]}]}
        proj.write(path, p)
        report = json.loads(run_cli("check", path, "--json")[1])
        self.assertEqual((report["tally"]["error"], report["tally"]["warning"]), (0, 0), report["findings"])
        self.assertIsNotNone(report["generated"])
        p["forms"]["nodes"][0]["fields"][0] = {"path": "exposes", "datatype": "xsd:string", "minCount": 1}
        proj.write(path, p)
        report = json.loads(run_cli("check", path, "--json", "--no-generate")[1])
        self.assertEqual([(f["source"], f["tab"]) for f in report["findings"] if f["level"] != "info"],
                         [("skill", "forms")])

    def test_generate_writes_the_asset_set_and_spares_a_readme_of_ones_own(self):
        out_dir = self.tmp / "metamodel"
        code, out, err = run_cli("generate", EXAMPLE, "--out", out_dir)
        self.assertEqual(code, 0, err)
        self.assertIn("is a placeholder", out)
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
        self.assertIn("generating again after a change, give --force", err)
        self.assertEqual(proj.load(out_dir / "data-products.studio.json")[0], other)
        # As the refusal says: generating again after a change replaces the copy.
        code, _, err = run_cli("generate", EXAMPLE, "--out", out_dir, "--force")
        self.assertEqual(code, 0, err)
        self.assertEqual(proj.load(out_dir / "data-products.studio.json")[0], example())
        # A base IRI of its own: nothing to note.
        other["meta"]["baseIri"] = "https://models.acme.com/data-products/"
        proj.write(self.tmp / "own-base.studio.json", other)
        code, out, err = run_cli("generate", self.tmp / "own-base.studio.json", "--out", self.tmp / "own-base")
        self.assertEqual(code, 0, err)
        self.assertNotIn("placeholder", out)
        # A host reserved for examples, which the studio does not note: the skill does.
        other["meta"]["baseIri"] = "https://meta.acme.example/data-products/"
        proj.write(self.tmp / "reserved.studio.json", other)
        code, out, err = run_cli("generate", self.tmp / "reserved.studio.json", "--out", self.tmp / "reserved")
        self.assertEqual(code, 0, err)
        self.assertIn("note: the base IRI https://meta.acme.example/data-products/ is a placeholder", out)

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
