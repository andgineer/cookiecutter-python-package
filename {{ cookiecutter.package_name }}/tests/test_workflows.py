from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
PUBLISHERS = {"pip_publish.yml": "publish"{% if cookiecutter.docker %}, "dockerhub.yml": "build"{% endif %}}


def _workflow(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _inputs(job: dict, action: str) -> dict:
    return next(step["with"] for step in job["steps"] if step.get("uses", "").startswith(action))


@pytest.mark.parametrize(("name", "publisher"), PUBLISHERS.items())
def test_a_release_is_published_only_by_a_tag_and_only_after_the_gate(name, publisher):
    workflow = _workflow(name)
    jobs = workflow["jobs"]

    # YAML 1.1 reads the key `on` as true.
    assert workflow[True] == {"push": {"tags": ["v*.*.*"]}}
    assert jobs[publisher]["needs"] == "checks"
    assert jobs["checks"] == _workflow("pip_publish.yml")["jobs"]["checks"]
    assert _inputs(jobs[publisher], "actions/checkout@")["fetch-depth"] == 0


def test_the_gate_reads_the_tests_of_the_default_branch():
    gate = _workflow("pip_publish.yml")["jobs"]["checks"]["steps"][0]["env"]["TEST_WORKFLOW"]
    assert _workflow(gate)[True]["push"] == {"branches": ["master", "main"]}


def test_only_the_package_workflow_creates_the_release_on_the_pushed_tag():
    releasing = [
        name for name in PUBLISHERS if "action-gh-release" in (WORKFLOWS / name).read_text("utf-8")
    ]
    assert releasing == ["pip_publish.yml"]
    release = _inputs(_workflow("pip_publish.yml")["jobs"]["publish"], "softprops/")
    assert release["tag_name"] == "${{ "{{" }} github.ref_name {{ "}}" }}"
