"""Helpers for SWE-bench datasets.

A SWE-bench task is one GitHub issue in one repo, so it differs from a commit0 repo:
it is identified by its instance id, it is graded on a fixed list of tests, and those
tests are not always named the way pytest names them.
"""

import json
import re
from pathlib import Path
from typing import Any

# Has the same tasks as our SWE-bench dataset, plus the text of each issue.
PROBLEM_STATEMENT_DATASET = "princeton-nlp/SWE-bench_Verified"

# Django's tests need its own runner. Under plain pytest they fail to import.
DJANGO_TEST_CMD = (
    "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1"
)

PASSING_OUTCOMES = {"passed", "xfailed"}


def is_swebench(dataset_name: str) -> bool:
    """Whether a dataset holds SWE-bench tasks."""
    return "swe" in dataset_name.lower()


def is_django(example: Any) -> bool:
    """Whether a task belongs to Django."""
    return example["repo"].split("/")[-1] == "django"


def is_pytest(example: Any) -> bool:
    """Whether a task belongs to pytest itself."""
    return example["repo"].split("/")[-1] == "pytest"


def is_scikit_learn(example: Any) -> bool:
    """Whether a task belongs to scikit-learn."""
    return example["repo"].split("/")[-1] == "scikit-learn"


def get_patched_files(patch: str) -> list[str]:
    """List the files that a patch touches."""
    return re.findall(r"^diff --git a/.* b/(.*)$", patch, re.MULTILINE)


def get_graded_tests(example: Any) -> list[str]:
    """List the tests that must pass for a task to be resolved."""
    test_ids = json.loads(example["test"]["FAIL_TO_PASS"]) + json.loads(
        example["test"]["PASS_TO_PASS"]
    )
    # "[100%]" is pytest's progress marker. It got into two of the upstream lists.
    return [test_id for test_id in test_ids if test_id != "[100%]"]


def get_test_files(example: Any) -> list[str]:
    """List the files that contain a task's graded tests.

    The list is empty when they are spread over the whole test suite.
    """
    files = {
        test_id.split("::")[0]
        for test_id in get_graded_tests(example)
        if "::" in test_id
    }
    if not files:
        # Django and SymPy test ids don't include a file name
        patched_files = get_patched_files(example["test"]["test_patch"])
        files = {file for file in patched_files if file.endswith(".py")}
    return sorted(files)


def to_django_labels(test_ids: str) -> str:
    """Convert test files to the labels that Django's test runner expects.

    For example, tests/auth_tests/test_forms.py becomes auth_tests.test_forms.
    """
    labels = [
        test_id.removeprefix("tests/").removesuffix(".py").strip("/").replace("/", ".")
        for test_id in test_ids.split()
    ]
    return " ".join(labels)


def parse_django_output(output: str) -> tuple[dict[str, str], float]:
    """Read the outcome of each test, and the runtime, from Django's test output.

    Adapted from SWE-bench's own log parser, which the graded test names come from:
    https://github.com/SWE-bench/SWE-bench/blob/main/swebench/harness/log_parsers/python.py
    """
    names = {"ok": "passed", "fail": "failed", "error": "error", "skipped": "skipped"}
    outcomes = {}
    runtime = 0.0
    running = None
    for line in output.splitlines():
        line = line.strip()
        if match := re.match(r"(.+?) \.\.\. +(ok|OK|FAIL|ERROR|skipped .*)$", line):
            outcomes[match.group(1)] = names[match.group(2).split()[0].lower()]
            running = None
        elif " ... " in line:
            # the test printed something before its result
            running = line.split(" ... ")[0]
        elif running is not None and line.startswith("ok"):
            outcomes[running] = "passed"
            running = None
        elif match := re.match(r"(?:FAIL|ERROR): (.+)$", line):
            outcomes[match.group(1)] = "failed"
        elif match := re.match(r"Ran \d+ tests? in ([\d.]+)s$", line):
            runtime += float(match.group(1))
    return outcomes, runtime


def get_swebench_names(nodeid: str) -> set[str]:
    """Get the names that SWE-bench may use for a pytest test.

    Its names were read from pytest's text output, which cuts them off at the first
    space. SymPy's names are only function names.
    """
    name = nodeid.split()[0]
    # paths are shortened to their last part, and Matplotlib's mouse buttons are numbers
    short_name = re.sub(r"\[/(?!/)[^*]*/([^/*]*)\]$", r"[/\1]", name)
    short_name = short_name.replace("MouseButton.LEFT", "1")
    short_name = short_name.replace("MouseButton.RIGHT", "3")
    return {name, short_name, nodeid.split("::")[-1]}


def parse_pytest_report(report: Any) -> tuple[dict[str, str], float]:
    """Read the outcome of each test, and the runtime, from a pytest JSON report."""
    # older versions of pytest-json-report write a list of test phases
    tests = report["tests"] if isinstance(report, dict) else report
    outcomes = {}
    runtime = 0.0
    for test in tests:
        runtime += test.get("call", test).get("duration", 0)
        for name in get_swebench_names(test["nodeid"]):
            # When several tests share a name, all of them have to pass
            if outcomes.get(name, "passed") in PASSING_OUTCOMES:
                outcomes[name] = test["outcome"]
    return outcomes, runtime


def grade(example: Any, log_dir: Path) -> dict[str, Any]:
    """Grade a task from the logs of its test run."""
    outcomes, runtime = {}, 0.0
    if is_django(example):
        output_file = log_dir / "test_output.txt"
        if output_file.exists():
            output = output_file.read_text(encoding="utf-8", errors="replace")
            outcomes, runtime = parse_django_output(output)
    else:
        report_file = log_dir / "report.json"
        if report_file.exists():
            outcomes, runtime = parse_pytest_report(json.loads(report_file.read_text()))

    graded_tests = get_graded_tests(example)
    num_passed = sum(outcomes.get(test) in PASSING_OUTCOMES for test in graded_tests)
    return {
        "name": example["instance_id"],
        "sum": runtime,
        "passed": num_passed / len(graded_tests),
        "num_passed": num_passed,
        "num_tests": len(graded_tests),
        "resolved": num_passed == len(graded_tests),
    }


__all__ = []
