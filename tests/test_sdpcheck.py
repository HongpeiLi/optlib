"""The independent checker of an SDP entry, validated against the solver (``sdpcheck``), and the publish step that
gives an SDP entry one (``Publisher.step_checker``)."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from instance_factory import compute, library, publish, sdp, sdpcheck

# The Lovász theta relaxation of a cycle whose vertices the seed shuffles.
GENERATOR = '''import random

DATA_FIELDS = {"n": "number of vertices of the cycle", "edges": "the cycle's edges, pairs [i, j] with i < j"}
SOLUTION_FIELDS = {"X": "the n x n matrix: symmetric, positive semidefinite, trace 1, zero on every edge"}


def generate_data(seed, profile):
    n = int(profile["n"])
    order = list(range(n))
    random.Random(seed).shuffle(order)
    return {"n": n, "edges": sorted(sorted([order[k], order[(k + 1) % n]]) for k in range(n))}


def build_model(data):
    n = data["n"]
    return {"sense": "maximize", "matrices": [{"name": "X", "size": n}], "scalars": [],
            "objective": {"constant": 0.0, "terms": [[["X", i, j], 1.0 if i == j else 2.0]
                                                     for i in range(n) for j in range(i, n)]},
            "constraints": [{"name": "trace", "terms": [[["X", i, i], 1.0] for i in range(n)], "lower": 1.0,
                             "upper": 1.0}]
            + [{"name": f"edge_{i}_{j}", "terms": [[["X", i, j], 1.0]], "lower": 0.0, "upper": 0.0}
               for i, j in data["edges"]]}
'''
SCHEMA = [{"name": "n", "type": "integer", "role": "size", "adjustable": True, "default": 7, "minimum": 5,
           "maximum": 400, "description": "number of vertices"}]
CHECKER = '''import numpy as np

OBJECTIVE_SENSE = "maximize"


def check_solution(data, solution):
    if "X" not in solution:
        return ["the solution has no matrix X"]
    X = np.array(solution["X"], dtype=float)
    n = data["n"]
    if X.shape != (n, n):
        return [f"X must be {n} x {n}"]
    issues = []
    if abs(np.trace(X) - 1.0) > 1e-6:
        issues.append("the trace of X must be 1")
    issues += [f"X[{i}][{j}] must be 0 on an edge" for i, j in data["edges"] if abs(X[i][j]) > 1e-6]
    if np.linalg.eigvalsh((X + X.T) / 2)[0] < -1e-6:
        issues.append("X must be positive semidefinite")
    return issues


def solution_objective(data, solution):
    return float(np.sum(np.array(solution["X"], dtype=float)))


def random_solutions(data, seed, count):
    return [{"X": (np.eye(data["n"]) / data["n"]).tolist()}][:count]
'''
ADAPTER = '''def solution_from_model(data, matrices, scalars):
    return {"X": matrices["X"]}
'''


@pytest.fixture
def solved(monkeypatch):
    """No sandbox, and a solver that returns the feasible point X = I/n of objective 1 for every model."""
    monkeypatch.setattr(compute, "sandbox_script", lambda run, config: None)

    def solve(path, limit, solver=None):
        n = sdp.formats().read_sdpa(Path(path).read_text())["blocks"][0]
        return {"solver": solver, "version": None, "raw_status": "OPTIMAL", "status": "optimal", "objective": 1.0,
                "dual_bound": 1.0, "seconds": 0.1, "iterations": 9, "numerical": False,
                "blocks": [(np.eye(n) / n).tolist()]}

    monkeypatch.setattr(sdp, "solve", solve)


def make_entry(root: Path) -> Path:
    entry = root / "sdp" / "theta-cycle" / "abc123"
    entry.mkdir(parents=True)
    (entry / "generator.py").write_text(GENERATOR)
    (entry / "parameter_schema.json").write_text(json.dumps(SCHEMA))
    (entry / "metadata.json").write_text(json.dumps({
        "id": "theta-cycle/abc123", "family_id": "theta-cycle", "version": "abc123", "created_utc": "2026-12-01",
        "generator_sha256": hashlib.sha256(GENERATOR.encode()).hexdigest()}))
    return entry


def write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_a_checker_passes_when_it_accepts_the_solvers_solutions_with_their_objective(tmp_path, solved):
    entry = make_entry(tmp_path / "library")
    adapter = write(tmp_path / "adapter.py", ADAPTER)
    report = sdpcheck.validate(entry, write(tmp_path / "checker.py", CHECKER), adapter, tmp_path / "good",
                               solver="brisk", limit=60)
    assert report["ok"] and set(report["seeds"]) == {"1", "2"}
    assert report["seeds"]["1"]["checker"]["objective"] == pytest.approx(1.0)
    # The seeds give different cycles, each built and written by the generator.
    assert json.loads((tmp_path / "good/seed_1/data.json").read_text()) != \
        json.loads((tmp_path / "good/seed_2/data.json").read_text())

    doubled = CHECKER.replace("return float(np.sum(", "return 2 * float(np.sum(")
    report = sdpcheck.validate(entry, write(tmp_path / "doubled.py", doubled), adapter, tmp_path / "doubled",
                               solver="brisk", limit=60)
    assert not report["ok"] and "the checker's objective of the solver's solution is 1.99" in sdpcheck.findings(report)
    assert report["seeds"]["1"]["checker"]["objective"] == pytest.approx(2.0)

    lenient = CHECKER.replace('return ["the solution has no matrix X"]', "return []")
    report = sdpcheck.validate(entry, write(tmp_path / "lenient.py", lenient), adapter, tmp_path / "lenient",
                               solver="brisk", limit=60)
    assert "check_solution accepts an empty solution" in sdpcheck.findings(report)

    strict = CHECKER.replace("abs(np.trace(X) - 1.0) > 1e-6", "abs(np.trace(X) - 2.0) > 1e-6")
    report = sdpcheck.validate(entry, write(tmp_path / "strict.py", strict), adapter, tmp_path / "strict",
                               solver="brisk", limit=60)
    found = sdpcheck.findings(report)
    assert "rejects the solver's solution, read by the adapter: the trace of X must be 1" in found
    assert "random_solutions builds no solution its own check_solution accepts" in found

    broken = write(tmp_path / "broken.py", ADAPTER.replace('matrices["X"]', 'matrices["Y"]'))
    report = sdpcheck.validate(entry, tmp_path / "checker.py", broken, tmp_path / "broken", solver="brisk", limit=60)
    assert not report["ok"] and "KeyError" in report["seeds"]["1"]["error"]


def test_an_sdp_entry_gets_the_replaced_versions_checker_else_one_the_agent_writes(tmp_path, monkeypatch, solved):
    root = tmp_path / "repo"
    old = root / "library" / "sdp" / "theta" / "old1"
    old.mkdir(parents=True)
    (old / "metadata.json").write_text(json.dumps({"id": "theta/old1", "created_utc": "2026-11-01"}))
    monkeypatch.setattr(library, "ROOT", root)
    run = tmp_path / "run"
    entry = make_entry(run / "publish" / "library")
    (run / "problem.json").write_text(json.dumps({"title": "Lovász theta of a cycle"}))
    stages, jobs = [], []

    class Client:
        model = "m"

        def call(self, stage, system, prompt, **kwargs):
            stages.append(stage)
            if stage == "publish_checker_adapter":
                assert "def build_model" in prompt and "SOLUTION_FIELDS:" in prompt
                return {"python_code": ADAPTER}
            assert "def build_model" not in prompt and "def generate_data" in prompt  # never the model
            if stage == "publish_checker_1":
                assert "A PREVIOUS CHECKER FAILED ITS VALIDATION" in prompt and "objective" in prompt
            return {"python_code": CHECKER}

    def submit(directory, config, generator, timeout, *, module, module_args):
        jobs.append(module_args[0])
        options = dict(zip(module_args[1::2], module_args[2::2]))
        report = sdpcheck.validate(Path(options["--entry"]), Path(options["--checker"]), Path(options["--adapter"]),
                                   directory / "work", solver=options["--solver"], limit=float(options["--limit"]))
        return {"success": True, "checker": report}

    config = {"collection": "sdp", "compute": {"backend": "local", "max_cpus": 2}, "replaces": "sdp/theta"}
    publisher = publish.Publisher(run, config, Client(), credentials=None, submit=submit,
                                  event=lambda *args, **kwargs: None, timeout=60)
    publisher.entry = entry
    # The replaced version's checker comes first; this one reports twice the objective and fails its validation.
    (old / "problem_checker.py").write_text(CHECKER.replace("return float(np.sum(", "return 2 * float(np.sum("))
    detail = publisher.step_checker()
    assert detail.startswith("a checker written for the entry") and "seeds 1 and 2" in detail
    assert stages == ["publish_checker_adapter", "publish_checker_1"] and jobs == ["checker", "checker"]
    assert (entry / "problem_checker.py").read_text() == CHECKER

    # A replaced version whose checker passes gives it, and the agent writes only the adapter.
    (entry / "problem_checker.py").unlink()
    (old / "problem_checker.py").write_text(CHECKER)
    stages.clear()
    assert publisher.step_checker().startswith("the checker of the version it replaces")
    assert stages == ["publish_checker_adapter"]
    # An entry with its own checker, or a MILP entry without one, needs no step.
    assert publisher.step_checker() == "the run's checker"
    publisher.collection = "milp"
    (entry / "problem_checker.py").unlink()
    assert publisher.step_checker() is None
