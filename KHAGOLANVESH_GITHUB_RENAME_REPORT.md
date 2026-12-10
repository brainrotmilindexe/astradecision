# KHAGOLANVESH — GitHub repository rename report

Date: 2026-12-10
Status: **completed and verified**

## 1. Repository identity

| Item | Value |
|---|---|
| Previous URL | https://github.com/brainrotmilindexe/astradecision |
| New URL | https://github.com/brainrotmilindexe/khagolanvesh |
| Method | GitHub repository rename through the authorized API |
| Repository ID | `1478029825` (unchanged) |
| Created | 2026-11-30 (unchanged) |
| Owner | `brainrotmilindexe` (unchanged) |
| Replacement repository created | No |
| Old repository deleted | No |
| Force-push used | No |

## 2. Pre-rename audit

| Component | Finding | Action |
|---|---|---|
| GitHub Pages | Disabled (`has_pages: false`) | None |
| Webhooks | None configured | None |
| GitHub Actions | One workflow, `ci.yml` | Verified after rename |
| Releases and tags | One release and one tag, `v1.0.0` | Preserved and verified |
| Branches | `main` plus dependency branches | Preserved |
| Render | Service `astradecision`, branch `main`, Docker, auto-deploy on commit | Verified after rename |
| Custom domain | None; service uses `astradecision.onrender.com` | Kept unchanged |
| Local Git remote | `origin` pointed to the old URL | Updated |
| Repository URL in files | README, citation, issue template config, Phase VII report | Updated |
| Package and deployment identifiers | `astradecision` in host, Docker, database and environment names | Kept for continuity |

## 3. History preservation

GitHub returned the same repository ID before and after the rename, so this is a
rename, not a new repository. The following remain available:

- Full commit history on `main`.
- All dependency branches created before the rename.
- Tag `v1.0.0` at commit `1e2673d`.
- Release `KHAGOLANVESH 1.0.0`, now served under the new URL.
- Open issues and pull requests.
- The frozen research baseline, E1 evidence and calculation registry. No
  scientific data or result was edited.

## 4. Local Git configuration

The local `origin` was changed to:

```
https://github.com/brainrotmilindexe/khagolanvesh.git
```

Results:

- `git remote -v` shows only the new fetch and push URL.
- `git fetch origin --prune` completed.
- `main` tracked `origin/main` at the new commit.
- Tag `v1.0.0` was fetched.
- `git ls-remote origin` lists `main` and `v1.0.0`.
- The old Git URL still resolves through GitHub's redirect and returns the same
  `main` and tag commits.

Authenticated push could not be tested from this workspace because no Git
credential is stored here. Remote writes were performed and verified through the
authorized GitHub integration.

## 5. References updated

| File | Change |
|---|---|
| `README.md` | Issue link and repository note now use `khagolanvesh`; host stays `astradecision.onrender.com` |
| `CITATION.cff` | `repository-code` now uses the new URL |
| `.github/ISSUE_TEMPLATE/config.yml` | Security and documentation links now use the new URL |
| `docs/README.md` | Naming section records the rename and the host exception |
| `docs/KHAGOLANVESH_STATUS.md` | Removes the old "repository rename not implemented" limitation |
| `CHANGELOG.md` | Adds the Phase VIII rename entry |
| `docs/PHASE_VII_REPOSITORY_REPORT.md` | Notes that the recorded repository was renamed |
| `KHAGOLANVESH_GITHUB_RENAME_REPORT.md` | This report |

Historical references to ASTRADECISION remain where they explain the original
identity, the deployed host or the research lineage. Deployment configuration
(`render.yaml`, `Dockerfile`, environment prefix and service name) is unchanged
because it is not the repository URL.

## 6. Deployment continuity

Render kept its connection and auto-deployed two commits after the rename
without reconnection:

| Deploy | Commit | Result |
|---|---|---|
| `dep-dcdhnif3sq1c73divlig` | `915fdbb` | live |

Verified on the live host:

- `GET /api/health` returns `status: ok`, app KHAGOLANVESH 1.0.0.
- `GET /api/catalog/status` reports a complete catalogue snapshot.
- The service URL remains `https://astradecision.onrender.com`.
- HTTPS, the health check path, the Docker build and the branch `main` are
  unchanged.

Render's stored repository string still shows the old URL. It works because
GitHub redirects the old URL, and the successful auto-deploys prove the link is
functional. Updating the repository link in the Render dashboard to the new URL
is optional and recommended for clarity.

## 7. Redirect and integration checks

| Check | Result |
|---|---|
| `https://github.com/brainrotmilindexe/astradecision` | 301 to the new repository |
| Old release URL | 301 to `.../khagolanvesh/releases/tag/v1.0.0` |
| Old Git fetch URL | returns the same `main` and `v1.0.0` commits |
| Old raw README URL | returns content |
| New repository page | loads with the README and file tree |
| New release page | HTTP 200 |
| GitHub Actions after rename | CI succeeded on the renamed repository |
| Render auto-deploy after rename | succeeded |

## 8. Final test results

| Test | Result |
|---|---|
| New repository URL | pass |
| README and file contents | pass |
| Branches and tag | pass |
| Local fetch and refs | pass |
| GitHub Actions | pass |
| Deployment trigger | pass |
| Live website and API | pass |
| Documentation links in the repository | updated to the new URL |
| Old repository redirect | pass |

## 9. Remaining manual actions

1. Optional: set the Render service repository link to the new URL in the Render
   dashboard. The current link works through GitHub's redirect.
2. Check external bookmarks, citations and messages that point to the old URL.
   GitHub redirects them, but third-party tools may cache the old name.
3. Set the GitHub social preview image in repository settings if desired.
4. Review the two open Dependabot pull requests when convenient.

No scientific data, research result, frozen baseline or deployment domain was
changed by this operation.
