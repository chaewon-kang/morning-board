"""The two workflows are checked as data: their triggers, permissions and order of steps."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DAILY = ".github/workflows/daily.yml"
CHECKS = ".github/workflows/checks.yml"
KEEPALIVE = ".github/workflows/keepalive.yml"
PROBE = ".github/workflows/probe.yml"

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


def test_a_push_of_records_only_does_not_rebuild_the_board():
    wf = load(DAILY)
    assert triggers(wf)["push"] == {"branches": ["main"], "paths-ignore": ["**/*.md", "docs/**"]}
    assert "schedule" in triggers(wf) and "workflow_dispatch" in triggers(wf)  # unchanged


def test_checks_workflow_runs_npm_test():
    wf = load(CHECKS)
    assert "npm test" in run_lines(wf)
    assert "push" in triggers(wf) and "pull_request" in triggers(wf)
    assert permissions(wf) == {"contents": "read"}


def test_checks_do_not_run_on_probe_branches():
    # A probe branch holds the addresses it asked about, which the stray-address test would flag.
    assert triggers(load(CHECKS))["push"] == {"branches-ignore": ["probe/**"]}


def test_daily_workflow_never_cancels_a_running_deploy():
    conc = load(DAILY)["concurrency"]
    assert conc["group"] == "pages" and conc["cancel-in-progress"] is False


def test_every_action_is_one_of_the_six_at_its_major_version():
    for rel in (DAILY, CHECKS, PROBE):
        for step in steps(load(rel)):
            if "uses" in step:
                name, _, version = step["uses"].partition("@")
                assert ACTIONS.get(name) == version, step["uses"]


def test_daily_workflow_uploads_only_public():
    wf = load(DAILY)
    uploads = [s for s in steps(wf) if "upload" in s.get("uses", "")]
    assert len(uploads) == 1 and uploaded_path(wf) == "public"


def test_daily_job_has_room_for_a_slow_morning():
    (job,) = load(DAILY)["jobs"].values()
    assert job["timeout-minutes"] == 20


def test_yesterdays_board_tells_404_from_a_failed_download():
    (step,) = [s for s in steps(load(DAILY)) if s.get("name") == "Fetch yesterday's published board"]
    script = step["run"]
    assert "%{http_code}" in script and "--max-time" in script
    assert "404)" in script and "200)" in script  # the two answers that let the run go on
    assert "exit 1" in script  # anything else stops the job; the published board stays
    assert "for attempt in 1 2 3" in script
    assert "|| rm -f" not in script  # a failed download is no longer mistaken for "no board yet"


def test_keepalive_only_reenables_the_daily_workflow_and_itself():
    wf = load(KEEPALIVE)
    assert "schedule" in triggers(wf) and "workflow_dispatch" in triggers(wf)
    assert permissions(wf) == {"actions": "write"}
    assert not any("uses" in s for s in steps(wf))  # no third-party action
    (step,) = steps(wf)
    # Itself too: a scheduled keepalive is paused by the same 60-day rule.
    assert step["run"].strip().splitlines() == ["gh workflow enable daily.yml", "gh workflow enable keepalive.yml"]
    assert step["env"] == {"GH_TOKEN": "${{ github.token }}", "GH_REPO": "${{ github.repository }}"}


def test_workflows_hold_no_secret_or_address():
    for rel in (DAILY, CHECKS, KEEPALIVE):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "@" not in re.sub(r"uses: [\w./-]+@v\d+(?:\.\d+\.\d+)?", "", text), "an address or a literal secret"
        for m in re.finditer(r"SARAMIN_KEY\s*:\s*(.*)", text):
            assert m.group(1).strip() == "${{ secrets.SARAMIN_KEY }}"


def test_probe_runs_only_on_probe_branches_and_may_only_write_contents():
    wf = load(PROBE)
    assert triggers(wf) == {"push": {"branches": ["probe/**"]}}
    assert permissions(wf) == {"contents": "write"}
    (job,) = wf["jobs"].values()
    assert job["timeout-minutes"] == 10


def test_probe_has_no_pages_step_and_commits_only_its_results():
    wf = load(PROBE)
    text = (ROOT / PROBE).read_text(encoding="utf-8")
    assert not any("pages" in s.get("uses", "") for s in steps(wf))
    assert "pages:" not in text and "id-token" not in text and "deploy" not in text.lower()
    lines = run_lines(wf)
    assert "uv sync --frozen --no-dev" in lines
    assert "uv run --no-dev python scripts/probe.py probe/targets.txt probe/results" in lines
    assert "git add probe/results" in lines
    assert "git add -A" not in text and "git add ." not in text
    assert index_of_step(wf, "probe.py") < index_of_step(wf, "git add")
