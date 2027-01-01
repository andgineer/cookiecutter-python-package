import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from invoke import task, Context, Collection
import time


DOCS_PATH = Path("docs")
DOCS_SRC_PATH = DOCS_PATH / 'src'


def get_allowed_doc_languages():
    """Detect languages as subfolders in docs/src/

    Ensure `en` is always first.
    """
    return ['en'] + [f.name for f in DOCS_SRC_PATH.iterdir() if f.is_dir() and f.name != "en"]


ALLOWED_DOC_LANGUAGES = get_allowed_doc_languages()
ALLOWED_VERSION_TYPES = ["release", "bug", "feature"]

{% if cookiecutter.docker %}
DOCKER_NAME = "{{ cookiecutter.package_name }}"  # default name for Docker image
DOCKER_FOLDERS = {"": "."}  # <image name>: <build context folder>
BUILD_TASK_PREFIX = 'build'
{% endif %}

def project_version() -> str:
    """Ask the project environment, as invoke itself may run from another one."""
    code = "from {{ cookiecutter.project_slug }} import __version__; print(__version__)"
    return subprocess.check_output(["python", "-c", code], text=True).strip()


@task
def version(_c: Context):
    """Show the current version."""
    print(project_version())


def ver_task_factory(version_type: str):
    @task
    def ver(c: Context, dry_run=False):
        """Tag the current commit as the next version; --dry-run only previews it."""
        suffix = " --dry-run" if dry_run else ""
        c.run(f"python scripts/release.py {version_type}{suffix}")

    return ver


{% if cookiecutter.dependencies != "uv" %}
@task
def compile_requirements(c: Context):
    "Convert requirements.in to requirements.txt and requirements.dev.txt."

    start_time = int(time.time())

    c.run("{% if cookiecutter.uv %}uv pip compile{% else %}pip-compile{% endif %} requirements.in --output-file=requirements.txt --upgrade")  # --refresh-package

    reqs_time = int(time.time())

    c.run("{% if cookiecutter.uv %}uv pip compile{% else %}pip-compile{% endif %} requirements.dev.in --output-file=requirements.dev.txt --upgrade")

    end_time = int(time.time())

    print(f"Req's compilation time: {reqs_time - start_time} seconds")
    print(f"Req's dev compilation time: {end_time - reqs_time} seconds")
    print(f"Total execution time: {end_time - start_time} seconds")

    {% if cookiecutter.pyproject %}
    c.run("scripts/include_pyproject_requirements.py requirements.in")
    {% endif %}


@task(pre=[compile_requirements]){% else %}@task{% endif %}
def reqs(c: Context):
    """Upgrade requirements including pre-commit."""
    c.run("pre-commit autoupdate"){% if cookiecutter.anaconda %}
    c.run("mamba update --all")
    c.run("mamba env export > environment.yml.tmp && grep -v 'prefix:' environment.yml.tmp > environment.yml && rm environment.yml.tmp"){% else %}{% if cookiecutter.dependencies == "uv" %}
    c.run("uv lock --upgrade"){% else %}
    c.run("{% if cookiecutter.uv %}uv {% endif %}pip install -r requirements.dev.txt")
    {% endif %}{% endif %}
    

@contextmanager
def docs_rendered(language: str):
    """Render docs sources for language specified.

    Copy language agnostic assets from en to non-en folders.
    Substitute language and site dir in config copy.

    Returns config copy path.
    """
    config_template_path = DOCS_PATH / "mkdocs.yml"
    common_path = DOCS_PATH / "common"
    src_path = DOCS_SRC_PATH / language

    build_docs_path = Path('build') / "docs"
    build_config_path = build_docs_path / "mkdocs.yml"
    build_src_path = build_docs_path / "src" / language
    site_dir = Path("site") if language == "en" else Path("site") / language

    config = config_template_path.read_text()
    config = config.replace("LANGUAGE", language)
    config = config.replace("SITE_DIR", str(site_dir))

    build_docs_path.mkdir(parents=True, exist_ok=True)
    build_config_path.write_text(config)
    shutil.rmtree(build_src_path, ignore_errors=True)
    shutil.copytree(src_path, build_src_path)
    if common_path.is_dir():
        shutil.copytree(common_path, build_src_path, dirs_exist_ok=True)
    yield build_config_path


def docs_task_factory(language: str):
    @task
    def docs(c: Context):
        """Docs preview for the language specified."""
        with docs_rendered(language) as config_copy_path:
            port = 8001
            c.run(f"open -a 'Google Chrome' http://127.0.0.1:{port}")
            c.run(f"zensical serve --config-file {config_copy_path} --dev-addr localhost:{port}")
    return docs


@task
def build_docs(c: Context):
    """Build docs in docs/site/."""
    for language in ALLOWED_DOC_LANGUAGES:
        with docs_rendered(language) as config_copy_path:
            c.run(f"zensical build --config-file {config_copy_path}")


@task
def uv(c: Context):
    """Install or upgrade uv."""
    c.run("curl -LsSf https://astral.sh/uv/install.sh | sh")


@task
def pre(c):
    """Run pre-commit checks"""
    c.run("pre-commit run --verbose --all-files")

{% if cookiecutter.docker %}
def docker_build_task_factory(name, target_dir):
    @task
    def docker_build(c):
        """Build Docker image. Place local-specific setup scripts to ../../docker-scripts."""
        shared_scripts_dir = "../../docker-scripts"
        scripts_copy_dir = os.path.join(target_dir, '.setup-scripts')
        try:
            args = f" --build-arg VERSION={project_version()}"
            if os.path.exists(shared_scripts_dir):
                os.makedirs(scripts_copy_dir, exist_ok=True)
                shutil.copytree(shared_scripts_dir, scripts_copy_dir, dirs_exist_ok=True)
                args += f" --build-arg SSL_CERT_FILE=/usr/local/share/ca-certificates/custom_cacert.crt"
            args += f" -t {DOCKER_NAME if name == BUILD_TASK_PREFIX else name.split('-')[-1]}"
            c.run(f"docker build {args} {target_dir}")
        finally:
            if os.path.exists(scripts_copy_dir):
                shutil.rmtree(scripts_copy_dir)
                pass

    return docker_build
{% endif %}

namespace = Collection.from_module(sys.modules[__name__])
for name in ALLOWED_VERSION_TYPES:
    namespace.add_task(ver_task_factory(name), name=f"ver-{name}")  # type: ignore[bad-argument-type]
for name in ALLOWED_DOC_LANGUAGES:
    namespace.add_task(docs_task_factory(name), name=f"docs-{name}")  # type: ignore[bad-argument-type]

{% if cookiecutter.docker %}
for name, folder in DOCKER_FOLDERS.items():
    task_name = f"{BUILD_TASK_PREFIX}-{name}" if name else BUILD_TASK_PREFIX
    namespace.add_task(
        docker_build_task_factory(task_name, folder), name=task_name
    )  # type: ignore[bad-argument-type]
{% endif %}