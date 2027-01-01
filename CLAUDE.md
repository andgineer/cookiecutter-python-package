# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Cookiecutter template for generating Python package projects with comprehensive tooling. The repository generates project scaffolds with CI/CD, testing, documentation, and publishing workflows pre-configured.

## Key Architecture

### Template Structure

- **Root level**: Contains `cookiecutter.json` configuration and `hooks/` directory
- **`{{ cookiecutter.package_name }}/`**: The actual template directory that gets rendered when users run cookiecutter
- **`hooks/post_gen_project.py`**: Post-generation hook that removes files based on user choices (e.g., removes requirements files if using uv lock)

### Cookiecutter Variables

The template uses Jinja2 templating with variables from `cookiecutter.json`:
- `package_name`: Kebab-case package name (e.g., 'my-awesome-package')
- `project_slug`: Python-safe name derived from package_name (underscores instead of hyphens)
- `uv`: Whether to use Astral's uv instead of virtualenv
- `anaconda`: Whether to use Anaconda environments
- `dependencies`: Choice between "uv" (uv.lock) or "pip-tools" (requirements.txt)
- `typechecker`: Choice between "mypy" or "pyright"
- `docker`: Whether to include Docker support

### Generated Project Architecture

#### Environment Management
- `activate.sh`: Sourced script (`. ./activate.sh`) that creates/activates virtual environments
  - Supports uv venv, virtualenv, or Anaconda
  - Checks for required Python version (3.12 by default)
  - Auto-installs dependencies on first run

#### Dependency Management
Generated projects support three approaches:
1. **uv lock** (modern, recommended): Uses `uv.lock` file and `uv sync --frozen`
2. **pip-tools**: Uses `requirements.in`/`requirements.dev.in` compiled to `.txt` files
3. **Anaconda**: Uses `environment.yml`

When using pip-tools, `scripts/include_pyproject_requirements.py` syncs requirements.txt into pyproject.toml's `project.dependencies` array.

#### Task Runners
Projects use **Invoke** (`tasks.py`): Python-based task runner with dynamic task generation

It provides:
- Releases: `ver-bug`, `ver-feature`, `ver-release` (`--dry-run` only previews), `version`
- Dependency updates: `reqs`
- Documentation preview: `docs-en/etc`
- Pre-commit: `pre`

#### Version Management
The Git tag `vX.Y.Z` is the version; no committed file holds it.
- `invoke ver-*` runs `scripts/release.py`, which only tags the current pushed commit of `main`/`master`
  and pushes that tag. A release has no commit or test run of its own.
- The next version follows the highest `vX.Y.Z` tag; a project without tags starts from `v0.0.0`.
- Any other commit builds as `<last release>+g<hash>`, which PyPI refuses. Without tags or Git data
  (shallow CI checkouts, source archives) the version starts with `0.0`.
- `src/{{ cookiecutter.project_slug }}/version.py` provides `__version__`: the installed version,
  or the Git version of the checkout for an editable install.

#### CI/CD Workflows
Located in `{{ cookiecutter.package_name }}/.github/workflows/`:

- **ci.yml**: Main CI workflow
  - Matrix build: Tests across Python 3.12, 3.13 on Ubuntu and Windows, 3.13 only on macOS
  - Primary build: Publishes coverage to coveralls/codecov
  - Allure: Publishes the test report to GitHub Pages, waiting for a running docs deployment
  - Uses `uv sync --frozen` (uv) or `pip install -r requirements.dev.txt` (pip-tools)

- **pip_publish.yml**: Runs when a version tag is pushed. Runs no tests: it looks up the CI run of that
  exact commit on the default branch, waits for it if needed, and publishes to PyPI only if it passed.
  Creates the GitHub release on the pushed tag

- **dockerhub.yml** (optional): Same trigger and the same `checks` job, pushes the image to Docker Hub.
  It creates no GitHub release, because `pip_publish.yml` creates the one for this tag

- **docs.yml**: Builds and publishes MkDocs documentation to GitHub Pages

- **static.yml**: Runs static analysis (ruff, mypy/pyright)

#### Documentation
- Uses MkDocs Material with multilingual support
- Docs in `docs/src/{lang}/` directories (en, ru, bg, de, es, fr)
- Auto-generates API reference from docstrings
- Published to GitHub Pages on gh-pages branch

## Common Development Commands

### Setting up a new project from this template
```bash
cookiecutter gh:andgineer/cookiecutter-python-package
```

Or for existing repository:
```bash
cookiecutter gh:andgineer/cookiecutter-python-package --overwrite-if-exists
```

### Testing template changes
When modifying the template, you'll need to:
1. Generate a test project: `cookiecutter . --overwrite-if-exists`
2. Test the generated project's functionality
3. Verify hooks execute correctly (check `hooks/post_gen_project.py`)

### Working with generated projects

#### Initial setup
```bash
. ./activate.sh  # Note the leading dot - must be sourced
pre-commit install
```

#### Running tests
```bash
pytest  # or make/invoke test if defined
```

#### Updating dependencies
With make:
```bash
make reqs
```

With invoke:
```bash
invoke reqs
```

#### Release
```bash
invoke ver-feature  # or ver-bug, ver-release; add --dry-run to preview
```
After a failed or cancelled CI run, rerun CI, then the failed publish job.

#### Preview documentation
```bash
make docs en  # English
make docs ru  # Russian
# Or: invoke docs-en, invoke docs-ru
```

## Important Template Patterns

### Conditional File Inclusion
The `post_gen_project.py` hook removes files based on cookiecutter choices. When adding new optional files, update `REMOVE_PATHS` list.

### Dynamic Task Generation
In `tasks.py`, tasks are dynamically generated using factory functions:
- `ver_task_factory()`: Creates release tasks for each type
- `docs_task_factory()`: Creates docs preview tasks for each language
- `docker_build_task_factory()`: Creates Docker build tasks when enabled

### Jinja2 Templating
Use `{% raw %}...{% endraw %}` blocks in workflow files to preserve `${{ }}` GitHub Actions syntax.

### Release Workflows
The `checks` job is the same in `pip_publish.yml` and `dockerhub.yml`; change both together
(the generated `tests/test_workflows.py` compares them).

## Configuration Files

- **pyproject.toml**: Main project metadata, build config, tool settings (ruff, pyright)
- **invoke.yml**: Invoke task runner configuration (optional)
- **.pre-commit-config.yaml**: Pre-commit hooks for black, mypy, ruff
- **mkdocs.yml**: Documentation site configuration
- **docker-compose.yml**: Docker Compose setup (optional)
