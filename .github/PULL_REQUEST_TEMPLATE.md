## Summary

Describe what changed and why.

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Scientific method or calculation
- [ ] Refactor or maintenance
- [ ] Security

## Scientific impact

Does this change a value, formula, dataset, experiment or research conclusion?

- [ ] No scientific impact
- [ ] Yes — described below

If yes, state the affected calculation or experiment, the snapshot used, and
whether the change is verified or exploratory.

## How it was tested

List the checks you ran and their results.

```bash
cd backend && python -m pytest -q
cd frontend && npx tsc -p tsconfig.json --noEmit
cd frontend && npm test
cd frontend && npm run build
```

## Screenshots

Add a screenshot for a visible interface change.

## Checklist

- [ ] I read `CONTRIBUTING.md`.
- [ ] I did not replace real data with mock data.
- [ ] I did not modify the frozen research baseline to make a test pass.
- [ ] I added or updated a regression test where appropriate.
- [ ] I updated the documentation for the changed behaviour.
- [ ] I did not commit secrets, credentials or local data.
- [ ] I noted anything I could not verify.
