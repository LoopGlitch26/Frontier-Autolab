# Releasing

A tag `v<version>` on main publishes that version to PyPI. The workflow ([ci.yml](../.github/workflows/ci.yml)) runs
the tests on Python 3.9 and 3.12, checks the tag matches `setup.cfg` and is on main, builds the package, installs the
wheel and the sdist in clean environments and runs them (`autolab ask` on the offline model, `autolab serve` serving
its page and scripts), then, once the maintainer approves, publishes by PyPI's trusted publishing: no token is stored
anywhere.

## Once, before the first release

1. The `pypi` environment, limited to tags `v*` and approved by the maintainer each time. PyPI checks the repository,
   the workflow file and the environment, not the git ref, and a tag on a commit outside main carries that commit's
   own workflow, which could drop the on-main check. So no branch or pull request can publish, and a `v*` tag
   publishes only after the maintainer approves the run (Actions, the run, Review deployments). `id` is the
   maintainer's GitHub user id (`gh api users/<login> --jq .id`):

   ```sh
   gh api -X PUT repos/Cygnux-Labs/Frontier-Autolab/environments/pypi --input - <<'EOF'
   {"reviewers": [{"type": "User", "id": 53336715}],
    "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
   EOF
   gh api -X POST repos/Cygnux-Labs/Frontier-Autolab/environments/pypi/deployment-branch-policies -f name='v*' -f type=tag
   ```

2. On pypi.org (an account with two-factor sign-in): Your account, Publishing, add a pending publisher for GitHub:

| Field | Value |
| --- | --- |
| PyPI project name | `frontier-autolab` |
| Owner | `Cygnux-Labs` |
| Repository name | `Frontier-Autolab` |
| Workflow name | `ci.yml` |
| Environment name | `pypi` |

The first publish creates the project and turns the pending publisher into its publisher. A pending publisher does
not reserve the name, so publish soon after adding it.

## Each release

1. On a branch: the new version in `setup.cfg` and `CITATION.cff`, and a `CHANGELOG.md` section with the same version
   listing what changed. Open a pull request and merge it on green CI.
2. Tag the release pull request's merge commit. Set `P` to that pull request's number and `V` to its version (below,
   a 0.2.1 merged as #13). It tags nothing unless the pull request is merged, its merge commit is on main, and that
   commit is the one that set `version = V` (its parent has another), so a wrong `P` stops it too; it says so when it
   stops:

   ```sh
   P=13; V=0.2.1; M=$(gh pr view "$P" --repo Cygnux-Labs/Frontier-Autolab --json state,mergeCommit --jq 'select(.state=="MERGED") | .mergeCommit.oid'); [ -n "$M" ] && git fetch origin && git merge-base --is-ancestor "$M" origin/main && git show "${M}:setup.cfg" | grep -qx "version = $V" && [ "$(git show "${M}^1:setup.cfg" | grep -cx "version = $V")" = 0 ] && git tag "v$V" "$M" && git push origin "v$V" || echo "No tag pushed: pull request $P must be merged into main and be the one that sets version $V."
   ```

3. Watch the run (`gh run watch`). A failed test, a tag that doesn't match, or a package that doesn't install and run
   stops it before PyPI. When the build passes, the publish waits: check the run is for the tag you pushed, on main,
   then approve it (Review deployments).
4. Check it as a person would: pypi.org/project/frontier-autolab shows the version, and in a fresh environment
   `pip install frontier-autolab==<version>` then `autolab ask "How many mid-sized firms are in the first target region?"`
   prints `"status": "completed"`. Then give a fresh coding agent only the README's one line, with HOME set to an
   empty folder: it should install this version, answer the free question, start the app and give the address from
   the app's own first line, and that app's lab list (`/api/labs`) answers 200. The first such run, after 0.2.0,
   found what 0.2.1 fixes.
5. Publish the GitHub release with the changelog section as its notes: `gh release create v<version> --notes-file <file>`.
6. Check every other place that names a version or an install line: README, [install.md](install.md),
   [agent-install.md](agent-install.md), `CITATION.cff`, and the paper.
