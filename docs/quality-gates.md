# Quality gates

Every push and pull request runs the read-only `tests` workflow. Its single
`tests` job fails on the first failed step. Gitleaks scans the full fetched
history and SHA-256 checks the demo CSV against the committed checksum.
Python 3.12 runs the unit and Streamlit dashboard tests. Ruff checks Python
files with documented exceptions in `ruff.toml`. Bandit scans `app.py` and
`pricing.py`. pip-audit checks the dependencies resolved from `requirements.txt`
for known vulnerabilities.

## Require the check on main

After a successful run, open Settings → Rules → Rulesets and create an active
branch ruleset targeting `main`. Require pull requests and status checks
before merging. Select the `tests` check from GitHub Actions, leave bypasses
empty and save. Alternatively, apply the same requirements under Settings →
Branches → Branch protection rules and include administrators.

## Limits

- This repository is private on a personal account. Enforcing [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
  or [branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) requires a paid plan.
- A solo owner cannot approve their own PR. Leave required approving reviews
  at zero. Human approval means the owner's deliberate merge after review.
- Actions cannot run the Codex/Claude reviews here. Complete cross-vendor
  review separately and record it in the PR checklist.
- Review changes to the workflow and checksum alongside the code and data.
  Scanners can miss problems. These checks offer no guarantee of absolute
  security or equivalence to the abandoned governance contract.
- The Sprint 1.5.1 prototype is abandoned and untrusted. See its review findings in the Ordewell task history.
