# Changelog

Notable changes to linked-archi-metamodelling. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

A release's section is its release notes: `make release-notes` prints it, and the release job
publishes that text on GitHub when the version is tagged.

## [Unreleased]

## [0.1.2] - 2026-12-17

### Added

- `pickup` and `diff` list, under *to look at*, what the person's changes may have left behind:
  texts that still use a name that went (an item removed, a word an id, a label or a predicate
  lost, a value removed; in any script that puts spaces between words, and in English plurals),
  a relationship whose parent changed while its line and ends did not, with how the new parent
  is drawn when la-studio has its language, and an attribute whose values changed while its
  definition did not.
- `pickup` and `diff` show the forms added, removed or changed in the studio's Forms tab, each
  field with its group, order and label, and each added item in a line: what it is a kind of,
  its ends, its datatype. A type, relationship or attribute renamed in the studio is reported
  once, not again in the forms; a form or a field group renamed in the Forms tab shows as
  removed and added.
- `check` warns of a form field whose values cannot be what its property holds: a datatype on a
  relationship's predicate (the studio's page starts a new field with `xsd:string`), and on an
  attribute a value class, a nested form or a datatype other than the attribute's. The field may
  name its property by id, CURIE or IRI.
- `check` notes a relationship letter that two relationships have, or that ArchiMate 4.0 has too,
  and a predicate label that is not a text.
- `generate` notes a placeholder base IRI: models made with the documents refer to it.
- The documentation covers a language that extends nothing, forms field by field, what to do
  when the person wants the documents before answering, and keeping the version handed over
  when the project is not in Git.

### Changed

- After `pickup`, the agent fixes what the person's own words settle, such as a term they
  renamed that a text still uses, and says what it changed. It still proposes the other fixes
  rather than making them.
- The agent drafts a form when the person asks for a requirement (each data product exposes a
  port); 0.1.1 left forms to the person. Before handing over, it fixes a warning that would make
  the documents wrong, such as a parent ArchiMate 4.0 does not have.
- The design guide keeps viewpoints to types (a value is no viewpoint, and no reason for a
  subtype), and asks before a relationship is turned round to make it required.
- The example's Ownership and Consumption have the letters w and u, which ArchiMate 4.0 does not
  use, and its framework label is left empty, so that it follows the title.
- `generate` says that generating again into the same folder after a change takes `--force`.
- `pickup` given the project file itself says to compare it with the version handed over by
  `git diff` or `la-metamodel diff`, then to format and check it.
- The design guide no longer asks a relationship without a parent to say why none fits; it names
  ArchiMate's association as a parent of last resort, for the person to choose.

### Fixed

- `check` said "0 line(s) differ" of a file that differed from the studio's form only in its
  final line break.
- `check` stopped with a traceback on a relationship whose predicate or predicate label was not
  a text, and on one whose parent was not a text in a project that extends a language la-studio
  does not bundle.

## [0.1.1] - 2026-12-17

### Added

- `check` notes what a person's edits in the studio can leave behind: a rule beyond its
  relationship's domain or range, the only types the ontology names for it, and a predicate
  label with none of the predicate's words.
- `check` notes a base IRI under a name reserved for examples (`.example`, `.test`, `.invalid`,
  `localhost`) as a placeholder.

### Changed

- `diff` and `pickup` recognise a rename by the places the item is referred to, when its label
  and definition changed too, and print changed texts in full.
- `check` reports a file not yet in the studio's form as info, not as a warning: `handoff`
  writes it so before the person opens it.
- Findings are counted with the studio's own words: errors, warnings and info.
- `handoff` says that the hosted page runs the newest studio, which may save a format the skill
  does not read yet, and names the studio's Checks tab.
- The example uses the purposes core-viewpoints publishes, and leaves the predicate labels to the
  generator.

### Fixed

- The skill no longer says that `check` compares a relationship's rules with those of a parent
  from ArchiMate 4.0: neither the studio nor `check` does. The documentation says what is
  checked, and what to do instead.
- `types archimate4` printed the version twice ("ArchiMate 4.0 4.0").
- The project format reference now covers relationship categories, viewpoints that name core
  stakeholders, concerns and purposes, attributes of relationship types, and requiring a
  relationship through a form.

## [0.1.0] - 2026-12-17

### Added

- The `linked-archi-metamodel` skill and its command, `la-metamodel`, for drafting a metamodel
  as a project of Linked.Archi Metamodel Studio (format `linked-archi-metamodel-studio/4`), with
  a person fine-tuning it in the studio:
  - `new` starts a project, optionally extending ArchiMate 4.0 pinned to its version, and writes
    it as the studio's *Save project* writes it;
  - `types` lists the element and relationship types of a language by name and hierarchy;
  - `check` runs the studio's checks through `la-studio lint`, adds the skill's own, and tries a
    generation;
  - `format` writes a project as the studio saves it;
  - `handoff` prints the steps for the person to open, fine-tune and save the project;
  - `diff` and `pickup` show what the person changed, with renames, and take their version;
  - `generate` and `import` have the studio write the semantic asset set, and read one back.
- `la-studio` is found through `LA_STUDIO`, then on `PATH`; without it, the command runs
  `@linked.archi/metamodel-studio@0.3` through `npx`.
- References on the project file, on designing a metamodel, and on the round trip through the
  studio; an invented example, Acme's data products, with the brief it was drafted from.

[Unreleased]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/linked-archi/linked-archi-metamodelling/releases/tag/v0.1.0
