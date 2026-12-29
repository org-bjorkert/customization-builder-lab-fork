# Customization builder

Adds Loop and Learn customizations to a LoopWorkspace fork. The workflow
commits patch files to the branch you build from. The source is never patched,
and a build applies the patches with `git apply`, in GitHub Actions or in Xcode
Cloud.

## Use

1. Fork this repository.
2. Add a secret `GH_PAT` to your fork (or to an organization you have access to):
   a classic token with the `repo` and `workflow` scopes, the same kind the Loop build uses. `workflow` is needed because the build workflow files are edited.
3. Open the Actions tab in your fork and enable workflows.
4. Run **Setup (first time only)**. It reads which customizations you have, including those in the build workflow, and creates the form My customizations. It changes nothing in your LoopWorkspace fork.
   - `target_repo`: empty means `<your builder fork owner>/LoopWorkspace`. Otherwise give another fork as `owner/name`.
   - `target_branch`: the branch you build from. Defaults to `main`. Empty means the fork's default branch.
5. Run **My customizations**, now and every time after that. What you have is already ticked.
   - Tick to add, untick to remove. The branch is made to match the boxes. Unticking every box removes all customizations.
   - Run it without changing anything to get the latest patches, for example after Loop was updated.
   - If GitHub refuses the run, the form is old. Reload the page and try again.
6. Read the job summary. It lists what was applied, what was not and why, and the warnings and notes for the applied customizations.
7. Build from that branch:
   - GitHub Actions: `build_loop_auto.yml` runs `git apply ./patches/* --allow-empty` in its "Customize Loop" step.
   - Xcode Cloud: `ci_scripts/ci_post_clone.sh` on the branch applies `patches/*.patch` before the build. The builder does not change it.

A failed selection pushes nothing.

To see new customizations in the list, use **Sync fork** on your builder fork. Setup then runs by itself and updates the form within a minute or so. Choose **Update branch** if GitHub asks. **Discard commits** removes the form, but not your customizations; run Setup to get it back.

To customize another repository or branch, run Setup with that `target_repo` and `target_branch`. My customizations is then for that branch.

## Moving from customizations in the build workflow

If `build_loop.yml` or `build_loop_auto.yml` on the branch has the Loop and Learn commands (`CustomizationSelect.sh` with names, or `curl` of a patch from `loopandlearn/customization`), Setup ticks those customizations in the form. The first run of My customizations installs the ticked ones as patches and removes the commands, so nothing is applied twice.

Setup stops if a customization is not available here, if a command is not recognized, or if the two workflow files list different customizations. The job summary says which line to look at.

## What the workflow changes on the branch

Each successful run adds one commit on top of the branch head, as a fast-forward push. It changes only:

- `patches/lnl-NN-<name>.patch`: copies of the upstream patch files, numbered in the order they are applied. The builder owns every `lnl-*` file and removes them on each run.
- `lnl-customizations.json`: the selection, the chosen variant per customization, and the commits of the builder and the patch repository used.
- `.github/workflows/build_loop.yml` and `build_loop_auto.yml`: the Loop and Learn commands are removed.

Other files in `patches/` are yours and are never changed. The trial applies them first. The final check applies everything in `patches/` in name order, as a build does, so a selection is only committed if that order works.

## What the workflow reads from where

- The builder code: `loopandlearn/customization-builder` at `main`, checked out at run time.
- The forms: workflow files in your fork of the builder. GitHub reads them before a run starts. Each run first updates your fork, and a changed list shows the next time you open the form. If the update fails, the summary says so; use **Sync fork** on GitHub.
- The patches: `loopandlearn/customization` at `main`, checked out at run time. Updating a patch upstream needs no change in your fork.
- Your LoopWorkspace fork: `target_repo` at `target_branch`, with submodules.

## How a selection is resolved

- `catalog.json` lists customizations in the order the build applies them, each with candidate patch files. A candidate can be limited to a branch (`main`, `dev`, `next-dev`) and can cover several customizations (combined variants).
- Each selected customization is trial-applied on the real source tree after the patches already chosen. The first candidate that applies is used.
- A combined variant is only used when every customization it covers is selected.
- Branches other than `main`, `dev` and `next-dev` get only the candidates without a branch limit, and the check decides whether they apply.

## Known limits

- `xdrip_cgm` is not supported. It needs a submodule cloned after the patch is applied, which the patch folder does not do. Builds that need it must use the GitHub workflow, not this one.
- Some customizations conflict with each other, for example `low_carb_limit` and `high_carb_limit`. The summary names the pair.
- Patch files are copied verbatim from upstream. The builder checks that they apply in order, not what they change.
- The builder code from upstream runs with your `GH_PAT`.

## How the form My customizations works

`.github/workflows/my-customizations.yml` exists only in your fork, so a sync with upstream does not conflict with it. `scripts/form.py` writes it in Setup and at the end of each run. Setup also runs by itself when a sync changes the list. Both read what is installed from the branch.

`form_state` says what was installed when the form was written. It has a single value, so GitHub refuses a form from an old browser tab, and a run stops if the branch was changed in another way since.

## Development

`scripts/make_workflow.py` generates `customize.yml` (Setup) and holds the template for My customizations. Run it after changing the template; `--check` fails if `customize.yml` is out of date. The boxes come from `catalog.json` when the form is written. Set `BUILDER_REPO` to generate the workflow for a test copy of this repository.

`python3 tests/test_selection.py` checks the form and migration logic in under a second. `tests/test_resolve.sh` checks patch resolution and needs a scratch checkout.

`scripts/resolve.py` needs only Python 3 and git. Run it against a checkout of your fork (with submodules) and a checkout of the patch repository:

```sh
python3 scripts/resolve.py --catalog catalog.json --patch-source ../customization --workspace ../LoopWorkspace --branch main --select profiles,basal_lock --state ../LoopWorkspace/lnl-customizations.json
```
