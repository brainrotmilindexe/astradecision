# KHAGOLANVESH Intelligence

## What it is

A grounded scientific guide inside the platform. It answers questions about
asteroids, concepts, calculations, experiments and navigation, using the live
records of this deployment.

It is **not** a generative chatbot. The engine is deterministic
(`grounded-registry-v1`). It reads:

- the SBDB catalogue and NHATS dataset through the existing service layer;
- the computation profile (`provenance.build_profile`);
- the concept registry (39 terms);
- the calculation registry (9 documented calculations);
- the experiment definitions E1–E6;
- the page registry.

## What every answer contains

| Field | Meaning |
|---|---|
| `answer` | Short statements built from records, not free generation |
| `citations` | Real destinations: knowledge tree, concept, API profile, page |
| `data` | The records used, including object, concept, formula, dataset id |
| `intent` | Concept, asteroid, ranking, experiment, navigation or search |
| `engine` | `grounded-registry-v1` |
| `disclaimer` | States that the answer is not an independent calculation |

The interface exposes "Data used in this answer" under every response.

## Modes

- **Simple** — plain meaning; formulas are omitted.
- **Scientific** — adds values, units, statuses and relationships.
- **Research** — adds formulas, sources, calculation version and limits.

The mode changes the explanation depth, not the underlying record.

## What it can do

- Explain any concept in the registry.
- Summarise an asteroid from its computation profile, including eccentricity,
  perihelion, period, diameter and accessibility when present.
- Report the active dataset and its limits.
- Describe experiments E1–E6 and their real status.
- Navigate to a workspace page.
- Search the catalogue, concepts, calculations and experiments.

## What it cannot do

- It cannot answer from general astronomical knowledge outside these records.
- It cannot invent or estimate a missing asteroid property.
- It cannot run an experiment from chat. Use the research studio.
- It cannot create a manuscript. Use a verified snapshot.
- It does not use a third-party language model, so no conversation data leaves
  the deployment for AI processing.

## Reliability rules

1. A missing value is reported, never filled.
2. A number appears only when it comes from a record.
3. Every answer links to the record it used.
4. Experiment status is quoted from the registry, including "unavailable".
5. A score is described as a preference result, not mission feasibility.
6. If search finds nothing, the answer says so.

## API

```
GET  /api/intelligence/meta
POST /api/intelligence/ask
     { "question": "...", "mode": "simple|scientific|research" }
```

## Future work

A language-model layer could make the wording more flexible. It would have to
call the same tools and keep the same citation contract. It is not implemented
here, and the assistant does not claim to be one.
