import os
import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def _load_hygiene_module():
    module_path = REPOSITORY_ROOT / "scripts" / "check_repository_hygiene.py"
    spec = spec_from_file_location("check_repository_hygiene", module_path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DeploymentPackagingTests(unittest.TestCase):
    def test_production_dependencies_are_exactly_pinned(self):
        requirements = (
            REPOSITORY_ROOT / "requirements.txt"
        ).read_text(encoding="utf-8").splitlines()
        dependencies = [line for line in requirements if line and not line.startswith("#")]
        self.assertTrue(dependencies)
        self.assertTrue(all("==" in line for line in dependencies))

    def test_container_runs_as_non_root_and_has_a_healthcheck(self):
        source = (REPOSITORY_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("USER 10001:10001", source)
        self.assertIn("HEALTHCHECK", source)
        self.assertIn('CMD ["python", "-m", "scripts.start_production"]', source)
        self.assertNotIn("COPY . .", source)

    def test_container_context_excludes_private_and_generated_content(self):
        source = (REPOSITORY_ROOT / ".dockerignore").read_text(encoding="utf-8")
        for entry in [".git", ".env", "docs", "uploads", "node_modules", "tests"]:
            self.assertIn(entry, source)

    def test_worker_entrypoint_configures_orm_in_a_fresh_process(self):
        source = (REPOSITORY_ROOT / "Dockerfile.worker").read_text(encoding="utf-8")
        self.assertIn('CMD ["python", "-m", "scripts.run_worker"]', source)
        subprocess.run(
            [sys.executable, "-c", (
                "import scripts.run_worker; "
                "from sqlalchemy.orm import configure_mappers; configure_mappers()"
            )],
            cwd=REPOSITORY_ROOT,
            env={
                **os.environ,
                "ENVIRONMENT": "test",
                "DATABASE_URL": "postgresql+psycopg2://test:test@127.0.0.1:1/test",
                "SECRET_KEY": "isolated-packaging-test-only-signing-key",
            },
            check=True,
            timeout=20,
        )

    def test_repository_hygiene_rejects_dependency_artifact_variants(self):
        hygiene = _load_hygiene_module()
        for path in [
            "beaconsystems.client/.bin/npm.cmd",
            "beaconsystems.client/node_modules_old/native.node",
            ".venv-py314-backup/Lib/package.py",
        ]:
            with self.subTest(path=path):
                self.assertTrue(hygiene.forbidden_tracked(path))

    def test_repository_hygiene_rejects_starter_placeholder_modules(self):
        hygiene = _load_hygiene_module()
        original_directory = Path.cwd()
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            services = root / "services"
            services.mkdir()
            (services / "placeholder.py").write_text(
                "class my_class(object):\n    pass\n",
                encoding="utf-8",
            )
            (services / "real.py").write_text(
                "class Provider:\n    def run(self):\n        return True\n",
                encoding="utf-8",
            )
            try:
                os.chdir(root)
                self.assertTrue(hygiene.placeholder_python("services/placeholder.py"))
                self.assertFalse(hygiene.placeholder_python("services/real.py"))
            finally:
                os.chdir(original_directory)

    def test_repository_hygiene_rejects_missing_project_items(self):
        hygiene = _load_hygiene_module()
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "present.py").write_text("VALUE = 1\n", encoding="utf-8")
            project = root / "Beacon.pyproj"
            project.write_text(
                """<Project xmlns="http://schemas.microsoft.com/developer/msbuild/2003">
  <ItemGroup>
    <Compile Include="present.py" />
    <Compile Include="services\\missing.py" />
  </ItemGroup>
</Project>
""",
                encoding="utf-8",
            )

            self.assertEqual(
                hygiene.missing_project_files(str(project)),
                ["services\\missing.py"],
            )

    def test_production_launcher_uses_environment_runtime_controls(self):
        source = (
            REPOSITORY_ROOT / "scripts" / "start_production.py"
        ).read_text(encoding="utf-8")
        for setting in ["API_BIND_HOST", "API_PORT", "API_WORKERS", "FORWARDED_ALLOW_IPS"]:
            self.assertIn(setting, source)
        self.assertIn("proxy_headers=True", source)

    def test_release_gates_include_security_scans(self):
        workflow = (
            REPOSITORY_ROOT / ".github" / "workflows" / "release-gates.yml"
        ).read_text(encoding="utf-8")
        development_requirements = (
            REPOSITORY_ROOT / "requirements-dev.txt"
        ).read_text(encoding="utf-8")

        self.assertIn("python -m pip_audit", workflow)
        self.assertIn("python -m bandit", workflow)
        self.assertIn("python -m ruff check", workflow)
        self.assertIn("--cov-fail-under=40", workflow)
        self.assertIn("run: alembic check", workflow)
        self.assertIn("npm audit --omit=dev --audit-level=moderate", workflow)
        self.assertIn("bandit==", development_requirements)
        self.assertIn("pip-audit==", development_requirements)
        self.assertIn("ruff==", development_requirements)


if __name__ == "__main__":
    unittest.main()
