# The round trip through Metamodel Studio

The agent drafts the project; the person fine-tunes it in the studio's page, where they see the
hierarchy as trees, the rules as a matrix, the notation as it will be drawn, and the checks as
they work; the agent takes their version back. The file is the only thing that travels.

## Before handing over

1. `la-metamodel check FILE` reports no errors.
2. If the project is in Git and the person wants commits, commit the version handed over:
   their changes then show as `git diff`.
3. `la-metamodel handoff FILE` writes the file in the studio's form if it was not, checks it
   again, and prints the steps below with the findings worth a look. It refuses while the project
   has errors: the person would meet them in the studio's Checks.

Pass the steps on with your questions: what you guessed and want the person to decide.

## The person's side

1. **Open the studio**, one of two ways:
   - `la-studio serve` (Node.js), then `http://127.0.0.1:8000/`: the release the skill reads,
     on this computer. `handoff` prints the command as it resolved it.
   - `https://linked-archi.github.io/metamodel-studio/`: nothing to install; the page runs in the
     browser, keeps the project in the browser's storage and uploads nothing. It runs the newest
     release, which may save a newer format than the skill reads (below).
2. **Open…** and choose the project file. The studio keeps one project at a time: opening
   replaces the one it had, and Undo brings it back.
3. **Fine-tune.** The tabs: Overview (identity, the languages extended), Elements,
   Relationships, Attributes, Forms, Relationship rules, Taxonomy, Viewpoints, Stakeholders &
   concerns, Notation, Generated files (the documents as they would be written), and Checks: the
   studio's own checks, which `la-metamodel check` runs too.
4. **Save project.** The browser downloads `<slug>.studio.json`, usually into the downloads
   folder. When a file of that name is there already, the browser adds a number to the name, as
   in `<slug>.studio (1).json`: take the newest.
5. Say where the saved file is.

*Export asset set* downloads the generated documents as a zip; the person need not use it, as
the agent generates them from the file.

## Picking up

```bash
la-metamodel pickup ~/Downloads/data-products.studio.json models/data-products.studio.json
```

It shows what the person changed (items added, removed, renamed and changed, rules, the
taxonomy's orders, the identity), with changed texts in full, writes their version over the
project file, and checks it. `--dry-run` shows the changes and writes nothing; run it first to
keep the version handed over until you have read them. Then:

- Carry on from their version. Never undo what they changed without asking; if a change looks
  like a mistake, ask.
- A rename made in the studio renames every reference with it; `pickup` reports it once, with
  what else changed in the item. It recognises one by what stayed: the rest of the item, its
  label, its definition, or the places it is referred to. An item referred to nowhere whose id,
  label and definition all changed shows as removed and added.
- If they left errors, fix them, or ask when the fix is not obvious.
- Look for loose ends their edits leave: a predicate renamed under its old label, rules that go
  beyond a relationship's range, a definition that no longer says what the rules allow. `check`
  notes the first two. Propose the fixes to the person rather than making them unasked.

## What can go wrong

- **The agent changed the file meanwhile.** `pickup` replaces the file, and the agent's change
  shows as undone in what it reports. Make the change again on the person's version.
- **Another metamodel's file.** When the saved file's slug or name differs from the project's,
  `pickup` refuses: the person may have opened another file, or renamed the metamodel on
  purpose. Ask; `--force` takes it.
- **A newer format.** A file saved by a newer studio than the skill reads is refused, never
  rewritten without the fields it does not know. Update the skill, or ask the person to use
  `la-studio serve`.
- **The person saved over the project file itself.** `pickup` cannot compare a file with itself:
  compare it with the version handed over, `git diff`.
- **Several hand-offs.** The person's browser keeps the last project it opened. Each hand-off
  starts with *Open…*, so that they work on the version handed over, not on an older one kept in
  the browser.
