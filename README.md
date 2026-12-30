### Updates
#### Sep 28, 2024:
If you want to use agent with the OpenAI o1 models, please run these installation commands to update packages ``pip install git+https://github.com/wenting-zhao/aider.git``.

---

# Commit0

<a href="https://commit-0.github.io/">Commit0</a> is a from scratch AI coding challenge. Can you create a library from commit 0?

<p align="center">
<img src="docs/arch.png" width="500px">
</p>

<p align="center">
  <a href="https://commit-0.github.io/">
    <img src="https://img.shields.io/badge/Read-Docs-green.svg"/>
  </a>
</p>


The benchmark consists of 57 core Python libraries. The challenge is to rebuild these libraries and pass their unit tests. All libraries have:

* Significant test coverage
* Detailed specification and documentation
* Lint and type checking

Commit0 is an interactive environment that makes it easy to design and test new agents. You can:

* Efficiently run tests in isolated environments
* Distribute testing and development across cloud systems
* Track and log all changes made throughout.

To install Commit0, run:

```
pip install commit0
```

Commit0 provides several commands to facilitate the process of cloning, building, testing, and evaluating repositories. Here's an overview of the available commands:

### Setup

<p align=center>
<img src="docs/commit0.gif" width="500px">
</p>

Use `commit0 setup [OPTIONS] REPO_SPLIT` to clone a repository split.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `repo_split` | str | Split of repositories to clone | |
| `--dataset-name` | str | Name of the Huggingface dataset | `wentingzhao/commit0_combined` |
| `--dataset-split` | str | Split of the Huggingface dataset | `test` |
| `--base-dir` | str | Base directory to clone repos to | `repos/` |
| `--commit0-config-file` | str | Storing path for stateful commit0 configs | `.commit0.yaml` |

### Build

Use `commit0 build [OPTIONS]` to build the Commit0 split chosen in the Setup stage.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `--num-workers` | int | Number of workers | `8` |
| `--commit0-config-file` | str | Path to the commit0 dot file | `.commit0.yaml` |
| `--verbose` | int | Verbosity level (1 or 2) | `1` |

### Get Tests

Use `commit0 get-tests REPO_NAME` to get tests for a Commit0 repository.

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `repo_name` | str | Name of the repository to get tests for | |

### Test

Use `commit0 test [OPTIONS] REPO_OR_REPO_PATH [TEST_IDS]` to run tests on a Commit0 repository.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `repo_or_repo_path` | str | Directory of the repository to test | |
| `test_ids` | str | Test IDs to run | |
| `--branch` | str | Branch to test | |
| `--backend` | str | Backend to use for testing | `modal` |
| `--timeout` | int | Timeout for tests in seconds | `1800` |
| `--num-cpus` | int | Number of CPUs to use | `1` |
| `--reference` | bool | Test the reference commit | `False` |
| `--coverage` | bool | Get coverage information | `False` |
| `--rebuild` | bool | Rebuild an image | `False` |
| `--commit0-config-file` | str | Path to the commit0 dot file | `.commit0.yaml` |
| `--verbose` | int | Verbosity level (1 or 2) | `1` |
| `--stdin` | bool | Read test names from stdin | `False` |

### Evaluate

Use `commit0 evaluate [OPTIONS]` to evaluate the Commit0 split chosen in the Setup stage.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `--branch` | str | Branch to evaluate | |
| `--backend` | str | Backend to use for evaluation | `modal` |
| `--timeout` | int | Timeout for evaluation in seconds | `1800` |
| `--num-cpus` | int | Number of CPUs to use | `1` |
| `--num-workers` | int | Number of workers to use | `8` |
| `--reference` | bool | Evaluate the reference commit | `False` |
| `--coverage` | bool | Get coverage information | `False` |
| `--commit0-config-file` | str | Path to the commit0 dot file | `.commit0.yaml` |
| `--rebuild` | bool | Rebuild images | `False` |

### Lint

Use `commit0 lint [OPTIONS] REPO_OR_REPO_DIR` to lint files in a repository.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `repo_or_repo_dir` | str | Directory of the repository to test | |
| `--files` | List[Path] | Files to lint (optional) | |
| `--commit0-config-file` | str | Path to the commit0 dot file | `.commit0.yaml` |
| `--verbose` | int | Verbosity level (1 or 2) | `1` |

### Save

Use `commit0 save [OPTIONS] OWNER BRANCH` to save the Commit0 split to GitHub.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `owner` | str | Owner of the repository | |
| `branch` | str | Branch to save | |
| `--github-token` | str | GitHub token for authentication | |
| `--commit0-config-file` | str | Path to the commit0 dot file | `.commit0.yaml` |

## Agent

### Config

Use `agent config [OPTIONS] AGENT_NAME` to set up the configuration for an agent.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `agent_name` | str | Agent to use, we only support [aider](https://aider.chat/) for now. | `aider` |
| `--model-name` | str | LLM model to use, check [here](https://aider.chat/docs/llms.html) for all supported models. | `claude-3-5-sonnet-20240620` |
| `--use-user-prompt` | bool | Use a custom prompt instead of the default prompt. | `False` |
| `--user-prompt` | str | The prompt sent to agent. | See code for details. |
| `--run-tests` | bool | Run tests after code modifications for feedback. You need to set up `docker` or `modal` before running tests, refer to commit0 docs. | `False` |
| `--max-iteration` | int | Maximum number of agent iterations. | `3` |
| `--use-repo-info` | bool | Include the repository information. | `False` |
| `--max-repo-info-length` | int | Maximum length of the repository information to use. | `10000` |
| `--use-unit-tests-info` | bool | Include the unit tests information. | `False` |
| `--max-unit-tests-info-length` | int | Maximum length of the unit tests information to use. | `10000` |
| `--use-spec-info` | bool | Include the spec information. | `False` |
| `--max-spec-info-length` | int | Maximum length of the spec information to use. | `10000` |
| `--use-lint-info` | bool | Include the lint information. | `False` |
| `--max-lint-info-length` | int | Maximum length of the lint information to use. | `10000` |
| `--pre-commit-config-path` | str | Path to the pre-commit config file. This is needed for running `lint`. | `.pre-commit-config.yaml` |
| `--agent-config-file` | str | Path to write the agent config. | `.agent.yaml` |

### Running

Use `agent run [OPTIONS] BRANCH` to execute an agent on a specific branch.
Available options include:

| Argument | Type | Description | Default |
|----------|------|-------------|---------|
| `branch` | str | Branch to run the agent on, you can specific the name of the branch | |
| `--backend` | str | Test backend to run the agent on, ignore this option if you are not adding `run_tests` option to agent. | `modal` |
| `--log-dir` | str | Log directory to store the logs. | `logs/agent` |
| `--max-parallel-repos` | int | Maximum number of repositories for agent to run in parallel. Running in sequential if set to 1. | `1` |
| `--display-repo-progress-num` | int | Number of repo progress displayed when running. | `5` |

## End-to-End Workflow

The following sequence runs an agent on a Commit0 split and evaluates the resulting code from start to finish:

1. **Set up the benchmark repositories**

   ```bash
   commit0 setup lite
   ```

   This clones each repository in the `lite` split into `repos/<repo_name>/` (configurable via `--base-dir`), checks out the base branch `commit0`, and saves the stateful configuration to `.commit0.yaml`.

2. **Build local Docker images (optional — only needed for `--backend local`)**

   ```bash
   commit0 build
   ```

   Skip this step if you are using the default `--backend modal` runner.

3. **Configure the agent**

   ```bash
   export ANTHROPIC_API_KEY="your-api-key"
   agent config aider --run-tests
   ```

   This writes the agent configuration to `.agent.yaml`. Omit `--run-tests` to run without test feedback.

4. **Run the agent on a target branch**

   ```bash
   agent run my-branch --backend modal
   ```

   For each repository in the split, the agent creates or checks out branch `my-branch` inside `repos/<repo_name>/` and commits its generated code directly to that git branch. Per-run logs and a snapshot of `.agent.yaml` are stored in `logs/agent/<repo_name>/my-branch/<timestamp>/` (configurable via `--log-dir`). Use `--backend local` to run tests in local Docker containers instead of Modal.

5. **Evaluate the generated code**

   ```bash
   commit0 evaluate --branch my-branch --backend modal
   ```

   This evaluates all repositories in the split on branch `my-branch` (or pass `--backend local` for Docker), writes pytest JSON/text reports to `logs/pytest/<repo_name>/my-branch/<hashed_test_ids>/report.json`, and prints the per-repo `num_passed/num_tests` summary, total runtime, and average pass rate.

   To run tests on a single repository instead of the full split:

   ```bash
   commit0 test simpy tests/test_event.py --branch my-branch --backend modal
   ```

### Output Locations

* **Cloned repositories and agent commits**: `repos/<repo_name>/` on branch `<branch>` (branched from `commit0`)
* **Stateful configuration files**: `.commit0.yaml` (from `commit0 setup`) and `.agent.yaml` (from `agent config`)
* **Agent logs and config snapshots**: `logs/agent/<repo_name>/<branch>/<timestamp>/`
* **Pytest reports and evaluation logs**: `logs/pytest/<repo_name>/<branch>/<hashed_test_ids>/report.json` (alongside `test_output.txt`, `pytest_exit_code.txt`, and `run_pytest.log`)

## SWE-bench

Commit0 can also run the tasks of SWE-bench Verified:

```bash
commit0 setup pallets__flask-5014 --dataset-name wentingzhao/SWE-bench_Verified
```

See [the SWE-bench docs](docs/swebench.md) for the full workflow.
