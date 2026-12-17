# Working on linked-archi-metamodelling

| Path | Holds |
|---|---|
| `README.md` | what the package is, installing it, a first run |
| `apm.yml` | the APM manifest: the skill the package installs |
| `skills/linked-archi-metamodel/` | the Agent Skill: `SKILL.md`, `references/`, `assets/`, and its runtime in `scripts/` |
| `tests/` | the tests, and `validate_skills.py`, which checks every `SKILL.md` |
| `CHANGELOG.md` | what changed, for whoever installs the package |

## Principles and conventions

- **The studio's project is the contract.** The skill writes Metamodel Studio projects and
  nothing else: the studio's command line, `la-studio`, checks them and generates the RDF. Never
  generate Turtle in this package, and never copy the studio's checks or generator into it.
- **The studio's form.** A file the skill writes is what the studio's *Save project* writes for
  the same project: `normalize` and `dumps` in `project.py` follow `emptyProject()` and
  `normalize()` of the studio's `js/core.js`, for the format named in `FORMAT`. When the studio
  changes its format, change both, and the test that compares them with the studio's own.
- **One release series.** `studio.py` names the series of `@linked.archi/metamodel-studio` the
  skill reads (`SERIES`), and `npx` runs no other. A newer format is refused, never rewritten.
- **Names and hierarchy only.** The skill shows the types of a language by name and hierarchy.
  Of a language la-studio bundles, it also names a relationship type's letter, line and ends,
  read from the studio's template when it runs: `check` to point out a letter both use, `pickup`
  and `diff` to say how a new parent is drawn. It never prints, copies or paraphrases a
  specification's definitions or other text, and the documentation tells the agent to write its
  own.
- **Standard library only.** The runtime is Python 3.10 or newer without packages, and Node.js
  for `la-studio`. Tests need nothing else; `validate_skills.py` needs PyYAML.
- **A skill is self-contained.** Its runtime code and assets live in its own directory, so that
  installing it is a copy or a link. Its name, command and version are in its package's
  `__init__.py`.
- **`SKILL.md`** has only the frontmatter keys `tests/validate_skills.py` accepts, and its
  version matches `apm.yml`. Detail goes to `references/`, loaded when the task needs it.
- **Invented data only.** Examples, tests and documentation use `example.org` and Acme. No real
  organisation's metamodel, names or IRIs, in files or in commit messages.
- **Comments** say why.
- **No working notes.** Don't add `.agents/`, `.kiro/`, `todo/`, plan or proposal files.

## Finishing a change

1. **Tests.** `make check` validates the skill and runs the tests. The tests that need the studio
   skip without it, so run them once with it: `la-studio` on `PATH`, or
   `LA_STUDIO="node /path/to/metamodel-studio/scripts/cli.js" make test`. A fixed bug gets a test
   that fails without the fix.
2. **The example.** `skills/linked-archi-metamodel/assets/examples/data-products.studio.json`
   must check with no errors and stay in the studio's form; a test holds both.
3. **Documentation.** The skill's `SKILL.md` and `references/` describe what the commands do;
   `README.md` stays short.
4. **`CHANGELOG.md`**, under *Unreleased*, written for someone who installs the package.

## Releasing

1. `make bump TO=X.Y.Z` sets the version in `apm.yml`, in `SKILL.md`, in the runtime package and
   in the README's install line; a test fails while any of them disagrees.
2. In `CHANGELOG.md`, *Unreleased* becomes `## [X.Y.Z] - YYYY-MM-DD`, and the links at its end
   follow.
3. Commit, push to `main`, and wait for CI. `make release-check` says whether the tree is ready.
4. Tag the commit `vX.Y.Z` and push the tag. The release job checks the tag against `apm.yml` and
   publishes the version's section of `CHANGELOG.md` as the release's notes.
