## SWE-bench

Commit0 can also run the 500 tasks of
[SWE-bench Verified](https://openai.com/index/introducing-swe-bench-verified/).
Each task is one GitHub issue in one repo. A task is resolved when all of the tests that
SWE-bench grades it on pass.

The commands are the same as for the Commit0 libraries. The differences are that you
pick a dataset in `setup`, and that tasks are named by their instance id, such as
`pallets__flask-5014`.

### Set up a task

```bash
commit0 setup pallets__flask-5014 --dataset-name wentingzhao/SWE-bench_Verified
```

This clones the repo into `repos/pallets__flask-5014/`, at the commit just before the
fix, on base branch `commit0`.

Instead of one task you can pass part of an instance id, such as `flask` or `sympy`, or
`all`. Every task gets its own clone and its own image, so make sure that you have
enough disk space before you set up many of them.

Then build the image if you want to run the tests with Docker:

```bash
commit0 build
```

You can skip this with `--backend modal`. The images are then built on Modal when a
task is run for the first time.

### Run the tests on your own fix

Commit a fix to a branch of the clone, and run the tests that you are interested in.
To see which tests the task is graded on, use `commit0 get-tests pallets__flask-5014`.

```bash
cd repos/pallets__flask-5014
git checkout -b my-fix
# change the code
git commit -am "my fix"
cd ../..
commit0 test pallets__flask-5014 tests/test_blueprints.py --branch my-fix --backend local
```

The tests of the real fix are added before the tests are run. If your branch changes the
same test files, those changes are left out.

Use `--reference` in place of `--branch my-fix` to test the real fix.

### Evaluate

```bash
commit0 evaluate --branch my-fix --backend local
```

For each task this runs the test files that contain the graded tests. It prints how many
of the graded tests passed, and how many tasks are resolved.

Some tests of `requests` call httpbin.org, so they can fail when that site is slow or
has changed.

Django has its own test runner. Commit0 uses it for Django tasks, so there is no
`report.json` or coverage for them. The results are read from `test_output.txt`.

### Run an agent

```bash
export ANTHROPIC_API_KEY="..."
agent config aider
agent run my-branch
commit0 evaluate --branch my-branch --backend local
```

The agent gets the text of the issue, which is loaded from
[princeton-nlp/SWE-bench_Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified).
It has to find the files to change by itself.

With `agent config aider --run-tests`, the agent also sees the results of the tests that
the task is graded on. This is useful to study execution feedback, but the scores can't
be compared to the SWE-bench leaderboard.
