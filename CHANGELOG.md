# Changelog

Notable changes to linked-archi-metamodelling. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

A release's section is its release notes: `make release-notes` prints it, and the release job
publishes that text on GitHub when the version is tagged.

## [Unreleased]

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

[Unreleased]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/linked-archi/linked-archi-metamodelling/releases/tag/v0.1.0
