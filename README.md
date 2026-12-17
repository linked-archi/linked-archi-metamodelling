# linked-archi-metamodelling

An Agent Skill for designing [Linked.Archi](https://meta.linked.archi) metamodels together with
a person: the agent drafts, and the person fine-tunes in
[Metamodel Studio](https://github.com/linked-archi/metamodel-studio).

**linked-archi-metamodel** writes a metamodel as a Metamodel Studio project: the element and
relationship types of a modelling language, or of an extension of one such as ArchiMate 4.0,
with their rules, attributes, notation, taxonomy and viewpoints. The project is one JSON file,
`<slug>.studio.json`, written exactly as the studio saves it. Then:

```bash
la-metamodel new models/data-products.studio.json --title "Data Products" --extends archimate4
la-metamodel types archimate4                     # the types it can extend: names and hierarchy
la-metamodel check models/data-products.studio.json
la-metamodel handoff models/data-products.studio.json
```

`check` runs the studio's own checks, through its command line `la-studio`, adds the skill's,
and generates the documents into a scratch folder to show that they generate. `handoff` prints
the steps for the person: open the file in the studio's page (`la-studio serve`, or the
[hosted page](https://linked-archi.github.io/metamodel-studio/), which uploads nothing),
fine-tune it, save it. Because the file was written as the studio saves it, the saved version
differs from it only where the person changed something. `la-metamodel pickup` shows those
changes, renames included, and takes the person's version as the project to carry on from:

```bash
la-metamodel pickup ~/Downloads/data-products.studio.json models/data-products.studio.json
la-metamodel generate models/data-products.studio.json --out metamodel/
```

`generate` has the studio write the semantic asset set: the OWL ontology, SHACL shapes, SKOS
taxonomy, viewpoints, notation and the `arch:Metamodel` manifest, with a README that says how to
publish them and load them in la-gram. Nobody writes the metamodel's RDF by hand.
`la-metamodel import` reads a published metamodel's Turtle into a project, to change it the same
way. The skill's [SKILL.md](skills/linked-archi-metamodel/SKILL.md) says how an agent uses it,
and its [references](skills/linked-archi-metamodel/references/) describe the project file and
how to design a metamodel.

## Install

With [APM](https://microsoft.github.io/apm/), from the project that will use the skill:

```bash
apm install linked-archi/linked-archi-metamodelling#v0.1.0
apm install /absolute/path/to/linked-archi-metamodelling   # a local clone
```

The tag pins a release; without it, APM installs `main` as it is. The
[CHANGELOG](CHANGELOG.md) says what each release changed.

Or link the skill into an agent's skills folder from a clone:

```bash
make install-local SKILLS_DIR=~/.claude/skills
```

## Requirements

- Python 3.10 or newer; the skill uses its standard library only.
- `la-studio`, from [@linked.archi/metamodel-studio](https://www.npmjs.com/package/@linked.archi/metamodel-studio)
  on npm, with Node.js 18 or newer: `npm install --global @linked.archi/metamodel-studio@0.3`.
  Without it, the skill runs that release through `npx`, which needs the network the first
  time. `LA_STUDIO` names another command, such as `node /path/to/metamodel-studio/scripts/cli.js`.

`la-metamodel doctor` says what it found.

## Working with the other Linked.Archi skills

Once la-gram loads the generated metamodel, the skills of
[linked-archi-authoring](https://github.com/linked-archi/linked-archi-authoring) write models
that use its types, and those of
[linked-archi-apm](https://github.com/linked-archi/linked-archi-apm) derive a graph profile from
its manifest and validate models against its shapes.

## Developing

`make check` validates the skill and runs the tests; `make help` lists the other targets.
[AGENTS.md](AGENTS.md) holds the conventions.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
