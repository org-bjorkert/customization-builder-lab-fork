#!/usr/bin/env python3
"""Keep the form My customizations in the user's builder fork up to date.

Usage:
  form.py --find-target                             give the repo and branch the form is for
  form.py <catalog.json> <LoopWorkspace checkout>   write the form if it differs
  ... --after-run                                   the same, with problems as warnings

The form is a workflow file that exists only in the fork, so a sync with
upstream never touches it. Needs gh with GH_TOKEN, and GITHUB_REPOSITORY.
"""

import base64
import json
import os
import re
import subprocess
import sys

import make_workflow
import selection

BRANCH = "main"


def api(*args):
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True)


def read_form(repo):
    """Return (text, sha) of the form in the fork, or ("", None)."""
    res = api(f"repos/{repo}/contents/{make_workflow.FORM}?ref={BRANCH}")
    if res.returncode:
        if "HTTP 404" in res.stderr:
            return "", None
        raise RuntimeError(res.stderr.strip())
    data = json.loads(res.stdout)
    return base64.b64decode(data["content"]).decode("utf-8"), data["sha"]


def target_of(text):
    """The (repo, branch) an existing form is for."""
    values = [re.search(rf'^      {key}: (".*")$', text, re.M) for key in ("TARGET_REPO", "TARGET_BRANCH")]
    return tuple(json.loads(v.group(1)) for v in values) if all(values) else None


def boxes(text):
    return set(re.findall(r"^      (\w+):\n        type: boolean$", text, re.M))


def find_target(repo):
    """The target from the Setup form, or on a sync the one the existing form is for."""
    form = os.environ["GITHUB_EVENT_NAME"] != "workflow_dispatch" and target_of(read_form(repo)[0])
    name, branch = form or (os.environ.get("TARGET_REPO_INPUT"), os.environ.get("TARGET_BRANCH_INPUT"))
    name = name or f"{os.environ['OWNER']}/LoopWorkspace"
    res = api(f"repos/{name}", "--jq", ".default_branch")
    if res.returncode:
        raise selection.Stop(f"{name} could not be read. Check that GH_PAT is set in this fork and still valid. If your "
                             "LoopWorkspace fork has another name or owner, run Setup and fill in target_repo.")
    branch = branch or res.stdout.strip()
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
        fh.write(f"repo={name}\nbranch={branch}\n")
    print(f"The form is for {branch} in {name}")


def update(repo, catalog, target):
    names, state = selection.current(catalog, target, os.environ["TARGET_REPO"], os.environ["TARGET_BRANCH"])
    text = make_workflow.render_form(catalog, names, state, os.environ["TARGET_REPO"], os.environ["TARGET_BRANCH"])
    old, sha = read_form(repo)
    if text != old:
        args = ["-f", "message=Update the My customizations form", "-f", f"branch={BRANCH}",
                "-f", "content=" + base64.b64encode(text.encode("utf-8")).decode("ascii")]
        if sha:
            args += ["-f", f"sha={sha}"]
        res = api("--method", "PUT", f"repos/{repo}/contents/{make_workflow.FORM}", *args)
        if res.returncode:
            raise RuntimeError(res.stderr.strip())
    print("Form written" if text != old else "Form is up to date")
    link = f"https://github.com/{repo}/actions/workflows/{os.path.basename(make_workflow.FORM)}"
    new = [e["title"] for e in catalog["customizations"] if old and e["name"] not in boxes(old)]
    lines = ["### Next", "", f"Open [My customizations]({link}) and choose Run workflow. "
             f"What you have now is already ticked: {', '.join(names) or 'nothing'}."]
    lines += [f"- New in the list: {title}" for title in new]
    selection.report("\n".join(lines))


def main(argv):
    repo = os.environ["GITHUB_REPOSITORY"]
    after_run = "--after-run" in argv
    try:
        if argv == ["--find-target"]:
            find_target(repo)
        else:
            with open(argv[0], encoding="utf-8") as fh:
                update(repo, json.load(fh), argv[1])
    except (selection.Stop, RuntimeError, ValueError) as exc:
        text = "The form My customizations was not updated."
        print(f"::{'warning' if after_run else 'error'}::{text} " + str(exc).replace("%", "%25").replace("\n", "%0A"))
        selection.report(f"> {text}" if after_run else f"## {text}\n\n{exc}")
        return 0 if after_run else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
