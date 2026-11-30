"""The two workflows are checked as data: their triggers, permissions and order of steps."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DAILY = ".github/workflows/daily.yml"
CHECKS = ".github/workflows/checks.yml"

ACTIONS = {
    "actions/checkout": "v7",
    "astral-sh/setup-uv": "v10.4.0",
    "actions/setup-node": "v7",
    "actions/configure-pages": "v6",
    "actions/upload-pages-artifact": "v5",
    "actions/deploy-pages": "v5",
}


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


def triggers(wf):
    # PyYAML reads the bare key `on` as the boolean True.
    return wf.get("on", wf.get(True))


def crons(wf):
    return [item["cron"] for item in triggers(wf)["schedule"]]


def permissions(wf):
    return wf["permissions"]


def steps(wf):
    (job,) = wf["jobs"].values()
    return job["steps"]


def index_of_step(wf, text):
    for i, step in enumerate(steps(wf)):
        if text in step.get("run", "") or text in step.get("uses", ""):
            return i
    raise AssertionError(f"no step mentions {text!r}")


def run_lines(wf):
    return [line.strip() for s in steps(wf) for line in s.get("run", "").splitlines()]


def uploaded_path(wf):
    (step,) = [s for s in steps(wf) if s.get("uses", "").startswith("actions/upload-pages-artifact")]
    return step["with"]["path"]


def test_daily_workflow_contract():
    wf = load(DAILY)
    assert "0 21 * * *" in crons(wf) and "workflow_dispatch" in triggers(wf)
    assert triggers(wf)["push"]["branches"] == ["main"]
    assert permissions(wf) == {"contents": "read", "pages": "write", "id-token": "write"}
    assert index_of_step(wf, "fetch.py") < index_of_step(wf, "deploy-pages")
    assert uploaded_path(wf) == "public"


def test_checks_workflow_runs_npm_test():
    wf = load(CHECKS)
    assert "npm test" in run_lines(wf)
    assert "push" in triggers(wf) and "pull_request" in triggers(wf)
    assert permissions(wf) == {"contents": "read"}


def test_daily_workflow_never_cancels_a_running_deploy():
    conc = load(DAILY)["concurrency"]
    assert conc["group"] == "pages" and conc["cancel-in-progress"] is False


def test_every_action_is_one_of_the_six_at_its_major_version():
    for rel in (DAILY, CHECKS):
        for step in steps(load(rel)):
            if "uses" in step:
                name, _, version = step["uses"].partition("@")
                assert ACTIONS.get(name) == version, step["uses"]


def test_daily_workflow_uploads_only_public():
    wf = load(DAILY)
    uploads = [s for s in steps(wf) if "upload" in s.get("uses", "")]
    assert len(uploads) == 1 and uploaded_path(wf) == "public"


def test_workflows_hold_no_secret_or_address():
    for rel in (DAILY, CHECKS):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "@" not in re.sub(r"uses: [\w./-]+@v\d+(?:\.\d+\.\d+)?", "", text), "an address or a literal secret"
        for m in re.finditer(r"SARAMIN_KEY\s*:\s*(.*)", text):
            assert m.group(1).strip() == "${{ secrets.SARAMIN_KEY }}"
