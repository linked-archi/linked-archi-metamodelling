# Designing a metamodel people can model with

A metamodel is a promise to the people who will model with it: these are the things you can
say, and this is what they mean. Draft it so that the person who fine-tunes it in the studio
spends their time on what only they know (the names their organisation uses, the distinctions
that matter to it) and not on repairs.

## Start from the questions

Ask, or find in what you were given, who will read the models and what they need to find out:
"which products read from this one?", "does every output port have a contract?". Each question
becomes a concern; each concern needs the types and relationships that answer it, and a
viewpoint that shows them. A type no question needs is a type nobody will keep up to date.

## Extend before inventing

When the metamodel extends a language such as ArchiMate 4.0, make each new type a kind of the
type it is closest to (`la-metamodel types archimate4` lists them): a data product is a kind of
application component, a data contract a kind of business object. The new type keeps the
parent's meaning and its relationships, tools that know the parent can show it, and models stay
comparable with those that use the language alone. Choose the parent by what the thing *is*,
not by how it is drawn.

A relationship that is a kind of a relationship of the language names it as `parent`: exposing a
port is a composition (the port is part of the product), providing a dataset is an access. Its
rules must then be pairs the parent allows: the parent's shapes apply to it as well. Nothing
checks this for a parent of ArchiMate 4.0 (the studio compares rules only with a parent in the
same project), so choose a parent whose meaning fits, and when unsure whether it allows a pair,
put the question to the person. A relationship that is a kind of none of them has no parent.
ArchiMate 4.0's association (`am4:Association`, or `am4:DirectedAssociation` for one that reads
in one direction) can be the parent of last resort, so that tools that know ArchiMate show it as
one: draft without it, and ask the person whether they want it.

## A language of its own

A metamodel that extends nothing (`new` without `--extends`) still stands on Linked.Archi's
core: a type without a parent is a kind of `arch:Element`, a relationship type a kind of
`arch:QualifiedRelationship`, and the ontology imports the core (`owl:imports arch:`). That is
what la-gram and the other tools read, and nothing of another language comes with it. Its types
and relationships have no parents of another language to choose; the rest of this page applies
as it is.

## Few types, each for a reason

- A distinction that only records a value (a classification, a status, a tier) is an attribute,
  not a subtype.
- A subtype earns its place when it has relationships, rules, attributes or a notation of its
  own: an output port is governed by a contract, an input port is not.
- An abstract type groups subtypes that share relationships (a port, of either kind, is exposed
  by a product). Nobody creates an element of an abstract type; rules name the concrete ones.

## Names and definitions

- Type ids are singular nouns in CamelCase (`DataContract`); labels are what people say ("Data
  Contract"). Add the other names people use as `altLabels`.
- A relationship type is a noun (`Ownership`), its predicate a verb read from the source
  (`owns`): "a data domain owns a data product". Choose the direction in which that sentence is
  natural, and don't add the inverse.
- The direction also decides what can be required. A form in the studio requires a relationship
  from the type it targets, along the predicate: "each data product exposes a port" can be
  required, "each port is exposed by a product" cannot. When the person needs a relationship
  required from the other side, ask before turning it round.
- A definition says what the thing is in this metamodel, in one or two sentences, and where it
  ends: what is not one. Not circular ("a data product is a product of data"), and never copied
  or paraphrased from a specification: write it for the domain.

## Rules, attributes and orders

- Rules list the pairs that make sense, by concrete type, and nothing else. A relationship with no
  rule constrains nothing; `check` notes it.
- An attribute has a datatype, the closed list of its values when there is one, and is required
  only when every element of its types must have it.
- The general order of proposal puts the relationship most often meant first: a modeller drawing
  a line from a product to a port most likely means that it exposes the port.

## Taxonomy and palette

- Group the types as a modeller looks for them in the palette (organisation, products, ports,
  data), every concrete type in one category.
- The diagram group order says which groups a diagram keeps in bands, top band first: put them in
  the order a diagram is read, from who is accountable down to the data.

## Viewpoints

One viewpoint for each question a stakeholder asks often, with the types that answer it. A type
the person asked for that answers none still belongs in the metamodel: show it in the viewpoint
closest to it, and ask which question it serves.

Name the stakeholders and the concerns it frames, the purpose (designing, deciding, governing)
and the view types: a diagram to see how things connect, a catalogue to list them, a matrix to
check pairs. Use a core stakeholder or concern where it is the same one
(`archvp:EnterpriseArchitect`, `archvp:DependencyConcern`), and define the domain's own where it
is not (a data product owner).

A viewpoint selects types, not values: "only the urgent work orders" is no viewpoint of its own,
and no reason for a subtype. Show the type; a view shows the elements its author puts in it.

## Notation

Give each family of types its colour and each type a shape that tells it from its siblings: data
stores as cylinders, documents as folders. Don't tell two types apart by red and green alone.
Abstract types are not drawn, so they need no notation. The person will adjust colours in the
studio, where they see them; draft something consistent, not final.

A relationship that is a kind of one of the extended language's is drawn as its parent is, or as
one of the parent's kinds is: the same line and ends. When you change its parent, change its
line and ends with it: the studio leaves them as they were, and *to look at* says how the new
parent is drawn. Relationship tables write each
relationship with its letter: give each one of its own, which the extended language does not use
(`check` names a letter used twice, or used by ArchiMate 4.0).

## Identity

- The base IRI is under a domain the publisher controls, stable across versions: what models
  will refer to. `https://meta.example.org/…` is a placeholder, and `check` says so.
- While drafting: `version` 0.1.0, `status` draft.
- The licence, the creator and the publisher are the person's to state; ask.

## Hand over with questions

Draft everything you can, and list what you guessed: a parent you were unsure of, a name that
could be two things, a rule you left out. The person answers in the studio, where they see the
whole metamodel at once, and `pickup` shows you what they decided.
