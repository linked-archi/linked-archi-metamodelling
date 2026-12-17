---
name: linked-archi-metamodel
description: Draft a Linked.Archi metamodel - the element and relationship types of a modelling language or of an extension of one such as ArchiMate 4.0, with their rules, attributes, notation, taxonomy and viewpoints - as a Metamodel Studio project that a person then fine-tunes in the studio's page. The agent writes the project file and checks it with the studio's own checks, hands it over with the steps to open, change and save it, reads back what the person changed, and has the studio generate the ontology, SHACL shapes, SKOS taxonomy, viewpoints, notation and manifest. Use for "design a metamodel for X", "extend ArchiMate with our own types", "a modelling language for our data products", "add a relationship type to our metamodel", "I changed it in the studio, carry on", "generate the metamodel's files".
license: Apache-2.0
compatibility: Needs Python 3.10 or newer (standard library only) and la-studio, the command line of Metamodel Studio, from npm (Node.js 18 or newer). Works on .studio.json project files; nothing is fetched at run time except la-studio through npx.
metadata:
  author: linked-archi
  version: "0.1.2"
  homepage: https://meta.linked.archi
allowed-tools: Read Bash(python3:*)
---

# Drafting a metamodel for a person to fine-tune in Metamodel Studio

The agent drafts, the person decides. Both work on one file, the studio's project
(`<slug>.studio.json`): the agent writes it as the studio saves it, the person opens it in the
studio's page, fine-tunes it and saves it, and the agent takes their version back and carries
on. Nobody writes the metamodel's RDF by hand: the studio's generator writes it from the
project, the same way for both.

## Invocation and companions

Owner command: `la-metamodel`. Resolution order, first hit wins:

1. `la-metamodel` on `PATH`;
2. `$LINKED_ARCHI_SKILLS_DIR/linked-archi-metamodel/scripts/la-metamodel`;
3. `scripts/la-metamodel` in this skill's directory.

Run it as `python3 <path>/la-metamodel …`. Run `la-metamodel doctor` when anything is
unresolved: it prints the Python and Node.js it runs with and how it finds `la-studio`.

Never search the filesystem for skills, scripts or project files, and never search from `/` or
`$HOME`. Work on the project file the user names, or start one where they say; if the command
cannot be resolved, report the missing piece and stop.

`la-studio` does the checking and the generating. It is resolved by `$LA_STUDIO` (a command,
e.g. `node /path/to/metamodel-studio/scripts/cli.js`), then `la-studio` on `PATH`, then
`npx --yes @linked.archi/metamodel-studio@0.3`, the release series the skill reads (network on
first use; set `LA_STUDIO_NPX=0` to forbid it). `check` notes an la-studio of another series.
`new`, `format` and `diff` work without it.

Companions, once the metamodel is generated and loaded in la-gram: `linked-archi-model` and
`linked-archi-view`, of the linked-archi-authoring package, write models that use its types;
`la-profile derive` and `la-validate run`, of the linked-archi-apm package, read its manifest
and shapes. The generated `README.md` gives their commands.

## When to use it, and when not

- "Design a metamodel for X", "a modelling language for our data products": `new`, then draft.
- "Extend ArchiMate 4.0 with our own types": `new --extends archimate4`; `types archimate4`
  lists what can be extended.
- "A language of our own", extending nothing: `new` without `--extends`.
- "Change the metamodel we published": `import` its Turtle documents into a project, then as
  above.
- "I've changed it in the studio": `pickup`.
- "Generate its files": `generate`.

Not for: models, the elements and relationships of an architecture (linked-archi-authoring);
writing or editing Turtle by hand; changing a language Linked.Archi publishes itself, such as
ArchiMate or BPMN; deciding for the person what a type means.

## The loop

1. **Understand.** Find out the domain and its vocabulary, who will model with the metamodel and
   what they need to see, the language it extends if any, and who publishes it: the base IRI,
   the creator, the publisher, the licence. Ask for what is missing; never invent an
   organisation's names or IRIs.
2. **Start the project:**

   ```bash
   la-metamodel new models/data-products.studio.json --title "Data Products" --extends archimate4 \
     --base https://meta.example.org/data-products/ --creator "Acme Data Platform Team" \
     --publisher Acme --license https://creativecommons.org/licenses/by/4.0/
   ```

   Name the file `<slug>.studio.json`: the studio's *Save project* gives it that name.
3. **Look at what it extends:** `la-metamodel types archimate4` lists the types by name and
   hierarchy, the parents a new type can have. A language that extends nothing skips this: its
   types stand on Linked.Archi's core alone (*A language of its own* in
   [designing-a-metamodel.md](references/designing-a-metamodel.md)).
4. **Draft** in the file, with your file tools or a short `python3` script: element types,
   relationship types with their predicates and rules, attributes, the taxonomy, an order of
   proposal, viewpoints, notation. Each field: [project-format.md](references/project-format.md).
   What makes a metamodel good: [designing-a-metamodel.md](references/designing-a-metamodel.md).
5. **Check:** `la-metamodel check FILE` runs the studio's checks and the skill's, and generates
   into a scratch folder. Repeat until it reports no errors, and read every warning: fix one that
   would make the documents wrong, such as a parent ArchiMate 4.0 does not have, before handing
   over. After editing the JSON, `la-metamodel format FILE`. To read what the studio would write,
   `la-metamodel generate FILE --out` a scratch folder.
6. **Hand over:** `la-metamodel handoff FILE` checks again and prints the steps for the person:
   open the studio, open the file, fine-tune, save. Pass them on with what you guessed and want
   them to decide, then wait. Don't change the file while they have it.
7. **Pick up:** `la-metamodel pickup SAVED FILE` shows what the person changed, renames
   included, writes their version over the file and checks it. Their changes stand: build on
   them, and never undo one without asking. Edits in the page can leave loose ends that are no
   error: texts that still use a name that went, a line that no longer fits a new parent, a range
   the rules matrix went beyond. `pickup` lists those it finds under *to look at*, and `check`
   notes more. Fix what the person's own words settle (they call teams crews: the texts say
   crew), and tell them; put the rest to them with the fix you propose. When they want the
   documents before answering, generate them and list what is still open.
8. Repeat 4 to 7 until the person is content, then **generate:**
   `la-metamodel generate FILE --out DIR`. It refuses while the project has errors.

The hand-off in detail, with what can go wrong: [studio-round-trip.md](references/studio-round-trip.md).

## Rules

- **The project is the source.** Generated files are rewritten from it: never edit them, and
  never write the metamodel's Turtle yourself.
- **The studio's form.** `new`, `format`, `handoff` and `pickup` write the file as the studio
  saves a project it has opened: every field filled in, in the studio's order. The person's save
  then differs from it only where they changed something, and `git diff` shows their changes. A
  type or category they add in the page may lack a few empty fields, which `pickup` fills in.
- **Definitions are written, never copied.** Give every type a label and a definition of what it
  means in this metamodel, in your own words. Don't copy or paraphrase a specification's text:
  `types` lists names and hierarchy only, for this reason.
- **Extend; don't restate.** A type that is a kind of a type of the extended language has it as
  its parent (`am4:ApplicationComponent`); a relationship that is a kind of one of its
  relationships names it as `parent`, and its rules must be pairs the parent allows, as the
  parent's shapes apply to it too. Nothing checks those pairs against a parent of ArchiMate 4.0
  (below): choose the parent by what the relationship means, and when unsure whether it allows a
  pair, ask the person rather than guess.
- **No placeholders left behind.** `check` notes a placeholder base IRI (`example.org`, a name
  under `.example`), a missing licence or creator. They are the person's to decide; ask before
  generating files for publication. Files to try out can be generated while answers are still
  open: name the open ones, and, while the base IRI is a placeholder, say that models made with
  the files refer to it.
- **Not under meta.linked.archi.** That namespace is Linked.Archi's own languages'. A metamodel
  of one's own is published under a domain its publisher controls.

## Commands

| Command | Does |
|---|---|
| `doctor [--json]` | what it runs with: Python, Node.js, la-studio and its version |
| `new FILE --title T [--extends archimate4] [--name --slug --prefix --base --description --creator --publisher --license] [--force]` | starts a project; refuses to replace a file without `--force` |
| `types archimate4 \| FILE.json \| FILE.ttl… [--json]` | the element and relationship types of a language: names and hierarchy |
| `check FILE [--json] [--all] [--no-generate]` | the studio's checks, the skill's, and a trial generation into a scratch folder; exit 1 on errors. Past 15, info findings are counted; `--all` lists them |
| `format FILE [--check]` | writes the file as the studio saves it; `--check` only says whether it is |
| `handoff FILE [--all]` | formats and checks it, and prints the steps for the person; refuses while it has errors |
| `diff BEFORE AFTER [--json]` | what changed, item by item, with renames |
| `pickup SAVED FILE [--dry-run] [--force]` | the person's saved version in place of the file, with what changed; refuses another metamodel's file without `--force` |
| `generate FILE --out DIR [--force]` | the ontology, shapes, taxonomy, viewpoints, notation and manifest, with a README and a copy of the project; refuses while the project has errors, and, without `--force`, to replace a README it did not write or the copy of another version (as when generating again after a change) |
| `import FILE.ttl… --out FILE [--force]` | a published metamodel's Turtle documents as a project |

Exit status: 0 done; 1 errors found, or refused; 2 wrong usage, or la-studio missing.

## What it reports

`check` lists each finding as `level tab id: message`, with the studio's levels. The tab is
where the person finds it in the studio (overview, elements, relationships, rules, attributes,
forms, taxonomy, viewpoints, stakeholders, notation). An error makes the generated documents
wrong, and `handoff` and `generate` refuse while there is one. A warning is probably unintended:
read each. Info is worth a look: a type in no taxonomy category, a relationship without a
notation letter, a placeholder IRI.

The skill adds its own:

- a warning for a base IRI under meta.linked.archi;
- info for the file not yet in the studio's form (`format` or `handoff` writes it so);
- info for a base IRI under a name reserved for examples (`.example`, `.test`);
- info for no licence, and for no creator;
- info for a rule beyond its relationship's domain or range: the ontology names only those;
- info for a predicate label with none of the predicate's words, or that is not a text;
- a warning for a form field whose values cannot be what its property holds: a datatype on a
  relationship's predicate; on an attribute, a value class, a nested form or a datatype other
  than its own;
- info for a relationship letter that two relationships have, or that the extended language
  has too;
- info for references into an extended language that la-studio does not bundle, which nothing
  can check. la-studio bundles ArchiMate 4.0 only.

Not checked by either: whether a relationship's rules are pairs its parent allows, when the
parent is ArchiMate 4.0's. The studio compares a relationship's rules with its parent's only when
the parent is in the same project. `check` does say when a parent or a rule names a type that
ArchiMate 4.0 does not have.

## Files

- [references/project-format.md](references/project-format.md): the project file, field by
  field.
- [references/designing-a-metamodel.md](references/designing-a-metamodel.md): how to design one
  that people can model with.
- [references/studio-round-trip.md](references/studio-round-trip.md): the hand-off, the
  person's side, and picking up their version.
- [assets/examples/data-products-brief.md](assets/examples/data-products-brief.md) and
  [assets/examples/data-products.studio.json](assets/examples/data-products.studio.json): an
  invented brief, and the project drafted from it, which checks with no errors.
