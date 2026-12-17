# Brief: a metamodel for Acme's data products

*Invented, as an example of what an agent is given. The project drafted from it is
[data-products.studio.json](data-products.studio.json).*

Acme's data platform team wants its architects to model data products in ArchiMate 4.0 models,
with types of their own:

- Each **data domain** (Sales, Logistics, Finance) owns data products and answers for them.
- A **data product** offers its data through **output ports** (a table, a topic, files, an API)
  and takes data in through **input ports**. An input port reads from another product's output
  port.
- A port serves **datasets**. We record how often a dataset is refreshed, and for how many days it
  keeps a record.
- Every output port should have a **data contract**: what it promises about its data. Each output
  port is classified public, internal or confidential.

Who reads the models: data product owners, who need to see what their product depends on and
whether their contracts are kept, and the teams that consume data, who need to find it and know
who owns it. Enterprise architects look at the whole landscape.

Publisher: Acme, by its data platform team, under CC BY 4.0. Where it will be published is not
decided yet.

## What the agent drafted, and asked

- Types: `DataDomain` (a kind of business actor), `DataProduct` (application component), the
  abstract `Port` (application interface) with `OutputPort` and `InputPort`, `Dataset` (data
  object), `DataContract` (business object).
- Relationships: `Ownership` (owns), `Exposure` (exposes, a kind of composition), `Provision`
  (provides, a kind of access), `Consumption` (consumes from), `Governance` (governs), each with
  its rules.
- Attributes: `classification`, required on an output port; `updateFrequency` and
  `retentionDays` on a dataset.
- Viewpoints: a landscape of domains, products and their dependencies; the contracts of each
  output port and the data it serves.
- Asked: where it will be published (the base IRI is a placeholder until then); whether an input
  port should also have a contract; whether "domain team" is the name people use for a data
  domain.
