# The project file

A Metamodel Studio project is one JSON file, `<slug>.studio.json`, of format
`linked-archi-metamodel-studio/4`. The studio fills in every field a file leaves out, so a draft
can be short; `la-metamodel format` then writes it in full, in the studio's order. The example,
[data-products.studio.json](../assets/examples/data-products.studio.json), has every part.

## Ids and references

- An **id** is a local name: a letter or `_`, then letters, digits, `-` and `_`. Element and
  relationship types are CamelCase (`DataProduct`, `Ownership`); predicates and attributes are
  lowerCamelCase (`owns`, `retentionDays`).
- Ids are unique within their scope, and each scope is one namespace of the generated documents:
  - concepts, `<base>onto#`: `elements`, `relationships`, `attributes`;
  - the taxonomy, `<base>tax#`: `taxonomy.categories`, `proposalOrders`;
  - viewpoints, `<base>viewpoints#`: `viewpoints`, `viewpointCategories`, `stakeholders`,
    `concerns`, `purposes`;
  - notation, `<base>notation#`: `shapes`.
- A **reference** to something of the project is its id (`"DataProduct"`). A reference to a type
  of an extended language is a CURIE with the prefix of an entry of `meta.imports`
  (`"am4:ApplicationComponent"`).
- A predicate is not an id of its own scope, but it may not be an element's id either.

## meta

| Field | Holds |
|---|---|
| `name` | the metamodel's local name (`DataProducts`): the manifest is `<base>metamodel#<name>` |
| `title` | its title (`Data Products`) |
| `slug` | the stem of its file names: lower-case letters, digits, `.` and `-` |
| `prefix` | its Turtle prefix (`dp`); the generator also uses the prefix followed by `sh`, `tax`, `vp`, `not` and `mm` |
| `baseIri` | the IRI the documents are published under, ending in `/`: `<base>onto#`, `<base>shapes#`, `<base>tax#`, `<base>viewpoints#`, `<base>notation#`, `<base>metamodel#` |
| `version` | the release of the documents (`0.1.0`); it makes the version IRIs |
| `languageVersion` | the version of the language they define (`1.0`) |
| `status` | `draft`, `testing`, `stable` or `deprecated` |
| `lang` | the language tag of labels and definitions (`en`) |
| `creator`, `publisher` | who writes it, who publishes it |
| `license` | the licence's IRI |
| `description` | what the metamodel is for, on every document |
| `created`, `modified` | dates, `YYYY-MM-DD` |
| `priorVersion` | the IRI of the version this one replaces, if any |
| `frameworkLabel` | the label of the framework the manifest is based on (`arch:basedOnFramework`), when it should differ from the title; empty, the title |
| `scopeNote`, `historyNote`, `changeNote` | optional texts of the manifest and the ontology |
| `imports` | the languages it extends (below) |
| `manifestStakeholders`, `manifestConcerns` | core stakeholders and concerns the metamodel serves, by bare name (below) |
| `notationSetName` | the local name of the notation set; empty for the default |
| `assets` | which optional documents to write: `shapes`, `taxonomy`, `viewpoints`, `notation` (`true` or `false`); the ontology and the manifest are always written |

**Extending a language.** An entry of `imports` is `{prefix, namespace}`; pinned to a version,
it also has `base`, as `la-metamodel new --extends archimate4` writes it:

```json
{"prefix": "am4", "namespace": "https://meta.linked.archi/archimate4/onto#",
 "base": {"metamodelIri": "https://meta.linked.archi/archimate4/metamodel#ArchiMate4",
          "version": "4.0", "ontologyVersionIri": "https://meta.linked.archi/archimate4/onto/4.0#"}}
```

The ontology then imports that version, and the manifest requires it. la-studio checks
references into ArchiMate 4.0, the language it bundles; references into another language are
checked by the studio's page once that language is loaded in it. Other languages Linked.Archi
publishes: ArchiMate 3.2 (`am`, `https://meta.linked.archi/archimate3/onto#`), BPMN 2.0 (`bpmn`),
the C4 model (`c4`), the Backstage catalog (`bs`) and LeanIX's meta model (`lmm`), each at
`https://meta.linked.archi/<name>/onto#`, with `<name>` `bpmn`, `c4`, `backstage`, `leanix`.

**Core stakeholders and concerns.** `manifestStakeholders` takes `ApplicationArchitect`,
`BusinessArchitect`, `CIO`, `EnterpriseArchitect`, `OperationsManager`, `ProductManager`,
`SoftwareDeveloper` and `SolutionArchitect`; `manifestConcerns` takes `BehaviorConcern`,
`DependencyConcern`, `DeploymentConcern`, `EvolutionConcern`, `GovernanceConcern`,
`IntegrationConcern`, `QualityConcern`, `StakeholderConcern` and `StructureConcern`. A viewpoint
refers to the same ones as CURIEs: `archvp:EnterpriseArchitect`.

## elements

```json
{"id": "OutputPort", "label": "Output Port", "altLabels": [], "definition": "Where consumers read …",
 "scopeNote": "", "example": "", "changeNote": "", "parents": ["Port"], "abstract": false,
 "categories": ["Ports"], "notation": {"fill": "#dff5e3", "stroke": "#2e7d32", "shape": "circle"}}
```

- `parents`: the types it specializes, of the project or of an extended language. A type with no
  parent is a type of its own; it is rarely what an extension wants.
- `abstract`: a type that only groups others; nobody creates an element of it, and it is not
  drawn, so its `notation` is not written.
- `categories`: the taxonomy categories it is in, which make the palette's groups.
- `notation`: `fill`, `stroke` and `font` colours as `#rrggbb`, and `shape`: `rectangle`,
  `rounded-rectangle`, `ellipse`, `circle`, `hexagon`, `diamond`, `parallelogram`, `octagon`,
  `cylinder`, `folder`, or the id of an own shape.
- `altLabels`, `scopeNote`, `example`, `changeNote`: optional texts.

## relationships

```json
{"id": "Consumption", "label": "Consumption", "predicate": "consumesFrom",
 "predicateLabel": "", "predicateDefinition": "", "notation": "u", "parent": "",
 "definition": "An input port reads the data of another product's output port.", "scopeNote": "",
 "changeNote": "", "domain": ["InputPort"], "range": ["OutputPort"], "categories": ["Dependency"],
 "style": {"line": "dashed", "source": "none", "target": "filled", "stroke": "#6a1b9a"}}
```

- The type (`Consumption`) is the relationship as a thing of its own, which a model's
  relationship is an instance of; the predicate (`consumesFrom`) is the direct link between the
  two elements. The generator writes both, and the qualified property between them.
- `predicateLabel`: leave it empty, and the generator labels the predicate with its own words
  ("Consumes From"), which follow it when it is renamed. Write one only when it should read
  otherwise.
- `notation`: the letter relationship tables write it with; give each relationship its own, one
  the extended language does not use. The studio notes a missing letter; `check` notes a letter
  used twice, or used by ArchiMate 4.0.
- `parent`: a relationship type it specializes (`am4:Access`). Its rules must be pairs the
  parent allows. The studio warns of a rule beyond a parent's in the same project; with a parent
  of ArchiMate 4.0 nothing compares them. The generator makes the relationship's type a subclass
  of the parent's; the predicate is not made a sub-property of the parent's predicate.
- `domain` and `range`: the element types it usually goes from and to; guidance for tools, not
  the rules. The ontology names them (`arch:domainIncludes`, `arch:rangeIncludes`), and editing
  the rules matrix does not change them: `check` notes a rule beyond them.
- `style`: `line` is `solid`, `dashed` or `dotted`; `source` and `target`, the line's ends, are
  `none`, `open`, `filled`, `hollow-triangle`, `diamond`, `filled-diamond`, `circle` or `half`;
  `stroke` is a colour.

## rules

Which pairs a relationship may join: `{"<relationship id>": ["<source>|<target>", …]}`.

```json
"rules": {"Exposure": ["DataProduct|OutputPort", "DataProduct|InputPort"]}
```

Name concrete types; a rule with an abstract or external type is kept but not shown in the
studio's matrix. A relationship with no rule is noted by `check`: nothing constrains it.

## attributes

```json
{"id": "classification", "label": "Classification", "definition": "Who may read …",
 "domain": ["OutputPort"], "datatype": "xsd:string", "values": ["public", "internal", "confidential"],
 "required": true, "multiple": false, "deprecated": false}
```

`datatype`: `xsd:string`, `xsd:boolean`, `xsd:integer`, `xsd:decimal`, `xsd:double`, `xsd:date`,
`xsd:dateTime`, `xsd:duration` or `xsd:anyURI`. `values` lists the allowed values, if only some
are. `values` are strings in the file whatever the datatype (`["1", "2", "3", "4"]`): the shapes
type them like the attribute, so an `xsd:integer` attribute's become the integers 1 to 4.
`required` and `multiple` become the shapes' minimum and maximum count; nothing sets a smallest
or largest number. `domain` may name relationship types as well as element types.

## taxonomy

```json
"taxonomy": {"label": "Data Products Concept Scheme",
  "categories": [{"id": "Elements", "label": "Elements", "parent": ""},
                 {"id": "Ports", "label": "Ports", "parent": "Elements", "standsFor": "Port",
                  "memberOrder": ["OutputPort", "InputPort"]}],
  "paletteGrouping": {"id": "PaletteGrouping", "members": ["Elements"]},
  "diagramGroupOrder": {"id": "DiagramGroupOrder", "members": ["Organisation", "Products", "Ports", "Data"]}}
```

- A category has `id`, `label`, `definition`, `parent` (a category), `standsFor` (the type it
  stands for, often an abstract one), `categoryOrder` and `memberOrder` (the order of its
  subcategories and of its members), and `orderLabel`.
- Members are not listed in the category: a type names its categories in `categories`.
- Relationship types are classified in the same `categories`, usually under a root of their
  own; the palette grouping concerns element types only.
- The studio notes a concrete element type in no category. An abstract one needs none: a
  category can stand for it (`standsFor`).
- `paletteGrouping.members`: the dimensions the palette groups element types by, the main one
  first: categories whose subcategories are the groups.
- `diagramGroupOrder.members`: the groups a diagram keeps in bands, the top band first.

## proposalOrders

The order in which a modeller proposes relationship types when a line is drawn:

```json
"proposalOrders": [{"id": "ProposalOrder", "members": ["Exposure", "Provision", "Consumption"]}]
```

One general order, with no `domain` and `range`. Another order applies to the pairs its `domain`
and `range` name, and lists the project's own relationship types only.

## Viewpoints

```json
"stakeholders": [{"id": "DataProductOwner", "label": "Data Product Owner", "definition": "…",
                  "concerns": ["ProductDependencies"]}],
"concerns": [{"id": "ProductDependencies", "label": "Product dependencies", "definition": "…"}],
"purposes": [],
"viewpointCategories": [{"id": "DataProductViewpoints", "label": "Data product viewpoints", "parent": ""}],
"viewpoints": [{"id": "ContractViewpoint", "label": "Contract Viewpoint", "definition": "…",
  "concepts": ["OutputPort", "Dataset", "DataContract", "Provision", "Governance"],
  "stakeholders": ["DataProductOwner", "archvp:EnterpriseArchitect"], "concerns": ["ContractCompliance"],
  "purposes": ["archvp:Governing"], "viewTypes": ["Diagram", "Matrix"], "categories": ["DataProductViewpoints"]}]
```

A viewpoint's `concepts` are the element and relationship types its views may show;
`viewTypes` are `Diagram`, `Catalog` and `Matrix`. Its `stakeholders`, `concerns` and `purposes`
may name the shared ones of core-viewpoints by CURIE, as well as the project's own:
stakeholders such as `archvp:EnterpriseArchitect`, concerns such as `archvp:DependencyConcern`,
and the purposes `archvp:Deciding`, `archvp:Designing`, `archvp:Informing` and
`archvp:Governing`. A stakeholder's own `concerns` may name shared concerns the same way. Use a
shared one where it fits, and define an own one only for what none covers. The studio does not
check that a CURIE exists.

## shapes and externalConcepts

`shapes` holds own shapes, drawn by path templates (`outline`, `detail`, `variables`, `contentBox`,
`labelBox`) with a core `fallback`. Drawing one is the person's work in the studio's Notation
tab; an agent uses the shapes above. `externalConcepts` lists types of other vocabularies the
project refers to (`{"ref": "arch:ModelConcept", "label": "…", "kind": "element", "parents": []}`);
leave it as the studio or an import wrote it.

## forms

The studio's Forms tab: SHACL property groups and fields for the metamodel's types, which the
shapes document gets besides the shapes generated from the rules and attributes. A project
without forms has no `forms`.

```json
"forms": {"groups": [{"id": "Interface", "labels": {"en": "Interface"}, "order": 1}],
  "nodes": [{"id": "ProductForm", "targetClasses": ["DataProduct"],
             "fields": [{"path": "exposes", "class": "Port", "minCount": 1, "group": "Interface"}]}]}
```

- A node is a form, the node shape `<id>-Form`, for the types in `targetClasses` (element or
  relationship types, by id or CURIE); with none, it is a form nested in another's field.
- A field is one property: `path`, a predicate or an attribute (by id, CURIE or IRI); `names`,
  its label by language; `group` and `order`, where the form shows it; what its values are:
  `datatype` for an attribute's, or `class` (a type) or `node` (a nested form's id) for a
  predicate's, never both kinds; `minCount` and `maxCount`.
- A group has `id`, `labels` by language, and `order`.

Forms are how a relationship is made required: a form that targets a type, with a field on the
relationship's predicate, the target type as its `class`, and a `minCount` (each data product
exposes at least one port). A field counts the links from the type the form targets, so neither
"each port is covered by a contract", read from the port's side, nor "a machine is in at most one
line", a count of the links to a type, can be written this way: name such a requirement in the
hand-off for the person to decide. Draft a form when the person asks for a requirement, and
otherwise leave `forms` as the studio wrote it.

The page starts a new field with the datatype `xsd:string` and a `maxCount` of 1. On a
relationship's predicate the datatype is to be cleared, as the values are elements (`check`
warns of one left), and a `maxCount` of 1 turns "at least one" into "exactly one". On an
attribute, give the field the attribute's datatype, or none: the attribute's own shape applies
too, so with another datatype every value fails (`check` warns of that too).
