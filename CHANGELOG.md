# Changelog

Notable changes to linked-archi-metamodelling. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

A release's section is its release notes: `make release-notes` prints it, and the release job
publishes that text on GitHub when the version is tagged.

## [Unreleased]

## [0.1.0] - Unreleased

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

[Unreleased]: https://github.com/linked-archi/linked-archi-metamodelling/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/linked-archi/linked-archi-metamodelling/releases/tag/v0.1.0
