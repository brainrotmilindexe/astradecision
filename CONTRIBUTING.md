# Contributing to KHAGOLANVESH

Thank you for helping improve the platform. This guide explains how to make a
change that is safe for the science and for the deployment.

## Before you start

- Read [README.md](README.md) and [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).
- For a large feature, open an issue first so the design can be discussed.
- For a security problem, follow [SECURITY.md](SECURITY.md) instead of opening a
  public issue.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

cd frontend
npm ci
cd ..
```

Run the API and the frontend dev server as described in the README.

## Scientific rules

These rules protect the research record:

1. **Do not replace real data with mock data** in production paths. Tests may use
   fixtures, but the application must read real records.
2. **Do not change the frozen NHATS baseline** to make a test pass. It is stored
   with its query, raw payloads, checksums and experiment evidence.
3. **Keep derived values traceable.** A new calculation needs an id, equation,
   variables, units, assumptions, implementation and validation note in the
   registry.
4. **Report missing values as missing.** Never fill a gap with zero, a mean or an
   invented estimate. If an estimate is allowed, label it and state the method.
5. **Do not mix trajectory opportunities.** Delta-v and duration must come from
   the same NHATS record.
6. **Do not claim a result is verified when it was not executed.** Use the real
   status: frozen, computed, unavailable or unverified.
7. **Keep preference scores separate from feasibility.** A ranking is a
   shortlisting aid, not a mission design.

## Code rules

- Keep numerical work in the backend. The frontend formats values; it does not
  score, normalise, sample or decide dominance.
- Validate inputs with Pydantic and parameterised SQL.
- Keep the API response shape stable unless the change is intentional and
  documented.
- Add a regression test for every confirmed defect.
- Do not delete or weaken an existing test. If a test is wrong, explain why in
  the pull request and change it carefully.
- Keep accessibility in mind: labels, focus, keyboard order and contrast.
- Do not add a dependency when the existing stack can do the job.

## Checks before a pull request

```bash
cd backend && ../.venv/bin/python -m pytest -q
cd frontend && npx tsc -p tsconfig.json --noEmit
cd frontend && npm test
cd frontend && npm run build
```

A pull request should pass all four. If a check cannot run, say why.

## Commit messages

Use a short imperative subject and a body that explains why the change is needed.

```
fix: return the exact asteroid match first in catalogue search

The ILIKE search sorted by semi-major axis, so "Eros" returned Anteros
before (433) Eros. Exact designations and names now rank first.
```

## Pull requests

Use the pull request template. Describe:

- what changed and why;
- the scientific impact, if any;
- the checks you ran and their results;
- anything you could not verify.

## Documentation

Update the README or a document under `docs/` when behaviour changes. Update
`docs/README.md` when a document is added or moved. Do not describe planned work
as if it is complete.

## License

By contributing, you agree that your contribution is licensed under the
repository's MIT License. The existing copyright line is not changed without
authorisation.
