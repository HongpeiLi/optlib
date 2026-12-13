"""The independent checker of an SDP entry's solutions (``problem_checker.py``), validated against the solver.

The workflow tests a MILP's model against an independent checker through the generator's solution functions. An SDP
generator has none, so the publish step ``checker`` validates the checker against the solver instead (``validate``,
inside a compute job): for SEEDS at the entry's defaults, the generated model's SDPA file is solved, a solution
adapter (``solution_from_model(data, matrices, scalars)``, written from build_model) reads the problem's solution in
the form of SOLUTION_FIELDS from the solver's matrices and scalars, and the checker must accept that solution, give it
the solver's objective value, reject an empty solution, and accept every solution its own random_solutions builds.
Generated code (the generator, the adapter and the checker) runs in the sandbox, as the scale's builds do; the harness
writes and solves the SDPA files.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

from . import compute, sdp

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (1, 2)
OBJECTIVE_TOL = 1e-5  # the relative difference allowed between the checker's objective and the solver's
CODE_SECONDS = 600  # one generation and build, or one adapter and checker run, in the sandbox
RANDOM_COUNT = 3
ADAPTER_FUNCTIONS = ("solution_from_model",)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _plain(value):
    """A value as JSON holds it: numpy arrays and numbers as lists and floats."""
    return json.loads(json.dumps(value, default=lambda item: item.tolist() if hasattr(item, "tolist") else str(item)))


def build(entry: Path, seed: int, folder: Path) -> dict:
    """Inside the sandbox: the entry's data and model at its defaults for one seed, written to ``folder`` (data.json,
    model.dat-s and the SDPA layout the solver's blocks are read back with)."""
    schema = json.loads((entry / "parameter_schema.json").read_text())
    profile = {item["name"]: item["default"] for item in schema if "default" in item}
    generator = _load(entry / "generator.py", "entry_generator")
    data = _plain(generator.generate_data(seed, copy.deepcopy(profile)))
    snapshot = sdp.extract(generator.build_model(copy.deepcopy(data)))
    folder.mkdir(parents=True, exist_ok=True)
    standard = sdp.write(snapshot, folder / "model.dat-s")
    (folder / "data.json").write_text(json.dumps(data))
    # What reads the solver's blocks back (``sdp.recover``) and gives the model's objective, without the entries.
    layout = {key: value for key, value in standard.items() if key not in ("entries", "c")}
    (folder / "layout.json").write_text(json.dumps({"sense": snapshot["sense"], "standard": _plain(layout)}))
    return {"matrices": len(snapshot["matrices"]), "scalars": len(snapshot["scalars"])}


def check(checker_path: Path, adapter_path: Path, folder: Path) -> dict:
    """Inside the sandbox: the adapter's solution of the solver's values (values.json) and what the checker says of it,
    of an empty solution and of its own random solutions."""
    data = json.loads((folder / "data.json").read_text())
    values = json.loads((folder / "values.json").read_text())
    public = {key: value for key, value in data.items() if key != "feasibility_witness"}
    adapter = _load(adapter_path, "solution_adapter")
    checker = _load(checker_path, "problem_checker")
    solution = _plain(adapter.solution_from_model(copy.deepcopy(data), copy.deepcopy(values["matrices"]),
                                                  copy.deepcopy(values["scalars"])))
    sense = getattr(checker, "OBJECTIVE_SENSE", None)
    report = {"sense": sense, "violations": [str(item) for item in checker.check_solution(copy.deepcopy(public),
                                                                                          copy.deepcopy(solution))][:10]}
    report["objective"] = float(checker.solution_objective(copy.deepcopy(public), copy.deepcopy(solution))) \
        if sense else None
    empty = checker.check_solution(copy.deepcopy(public), {})
    report["rejects_empty"] = isinstance(empty, list) and bool(empty)
    randoms = checker.random_solutions(copy.deepcopy(public), 7, RANDOM_COUNT)
    report["random_solutions"] = len(randoms) if isinstance(randoms, list) else None
    report["random_violations"] = [str(item) for item in randoms or []
                                   for item in checker.check_solution(copy.deepcopy(public), _plain(item))][:10] \
        if isinstance(randoms, list) else ["random_solutions must return a list"]
    return report


def _sandboxed(work: Path, arguments: list[str]) -> dict:
    """``python -m instance_factory.sdpcheck ARGUMENTS`` in the sandbox: the JSON its last line prints."""
    wrapper = compute.sandbox_script(work, {})
    sandbox = ["unshare", "--user", "--map-root-user", "--net", "--mount", "--fork", "bash", str(wrapper)] if wrapper else []
    try:
        done = subprocess.run([*sandbox, sys.executable, "-m", "instance_factory.sdpcheck", *arguments], cwd=ROOT,
                              capture_output=True, text=True, timeout=CODE_SECONDS)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"it took longer than {CODE_SECONDS} s") from None
    if done.returncode != 0:
        lines = [line.strip() for line in done.stderr.strip().splitlines() if line.strip()] or ["no output"]
        raise RuntimeError(" / ".join(lines[-3:])[:600])
    return json.loads(done.stdout.strip().splitlines()[-1])


def validate(entry: Path, checker_path: Path, adapter_path: Path, work: Path, *, solver: str, limit: float) -> dict:
    """Inside a compute job: the checker and the adapter tried on the solver's solutions of SEEDS at the entry's
    defaults. ``ok`` when, on every seed, the checker accepts the solution, gives the solver's objective, rejects an
    empty solution and accepts its own random solutions; each seed's findings otherwise."""
    report = {"ok": True, "solver": solver, "seeds": {}}
    work.mkdir(parents=True, exist_ok=True)
    for seed in SEEDS:
        folder = work / f"seed_{seed}"
        record = report["seeds"][str(seed)] = {}
        problems = []
        try:
            record["built"] = _sandboxed(work, ["--build", str(entry), str(seed), str(folder)])
            layout = json.loads((folder / "layout.json").read_text())
            solved = sdp.solve(folder / "model.dat-s", limit, solver)
            record["solver_status"] = solved["status"]
            if not solved["blocks"]:
                raise RuntimeError(f"{solver} returned no solution ({solved['raw_status']}) to check")
            standard = layout["standard"]
            objective = standard["sign"] * solved["objective"] + standard["constant"]
            matrices, scalars = sdp.recover({}, standard, solved["blocks"])
            (folder / "values.json").write_text(json.dumps(_plain({"matrices": matrices, "scalars": scalars})))
            found = _sandboxed(work, ["--check", str(checker_path), str(adapter_path), str(folder)])
        except Exception as error:  # generated code, or a solve without a solution: this seed's finding
            record["error"] = f"{type(error).__name__}: {error}"[:800]
            report["ok"] = False
            continue
        record.update(solver_objective=objective, checker=found)
        if found["violations"]:
            problems.append("the checker rejects the solver's solution, read by the adapter: "
                            + "; ".join(found["violations"][:5]))
        if found["sense"]:
            sign = -1.0 if found["sense"] != layout["sense"] else 1.0
            value = found["objective"]
            if value is None or not math.isfinite(value) or \
                    abs(sign * value - objective) > OBJECTIVE_TOL * (1.0 + abs(objective)):
                problems.append(f"the checker's objective of the solver's solution is {value!r}, the solver's "
                                f"{objective!r}" + (" (the senses differ, so the sign flips)" if sign < 0 else ""))
        if not found["rejects_empty"]:
            problems.append("check_solution accepts an empty solution")
        if not found["random_solutions"] or found["random_violations"]:
            problems.append("random_solutions builds no solution its own check_solution accepts"
                            + (": " + "; ".join(found["random_violations"][:3]) if found["random_violations"] else ""))
        record["problems"] = problems
        report["ok"] = report["ok"] and not problems
    return report


def findings(report: dict) -> str:
    """The validation's findings, for the author of the next checker."""
    parts = []
    for seed, record in report.get("seeds", {}).items():
        items = ([record["error"]] if record.get("error") else []) + list(record.get("problems") or [])
        if items:
            parts.append(f"seed {seed}: " + "; ".join(items))
    return " | ".join(parts)[:4000]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m instance_factory.sdpcheck")
    parser.add_argument("--build", nargs=3, metavar=("ENTRY", "SEED", "FOLDER"))
    parser.add_argument("--check", nargs=3, metavar=("CHECKER", "ADAPTER", "FOLDER"))
    args = parser.parse_args()
    if args.build:
        print(json.dumps(build(Path(args.build[0]), int(args.build[1]), Path(args.build[2]))))
    elif args.check:
        print(json.dumps(check(Path(args.check[0]), Path(args.check[1]), Path(args.check[2]))))
    else:
        parser.error("give --build or --check")
