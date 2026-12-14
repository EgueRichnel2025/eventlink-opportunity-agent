"""Keep application workflows independent from framework and adapter implementations."""

import ast
from pathlib import Path

FORBIDDEN_ROOTS = {
    "fastapi",
    "sqlalchemy",
    "alembic",
    "dramatiq",
    "apscheduler",
    "httpx",
    "pydantic",
    "pydantic_settings",
    "opentelemetry",
    "prometheus_client",
}
FORBIDDEN_AGENT_MODULES = {
    "opportunity_agent.api",
    "opportunity_agent.ai",
    "opportunity_agent.connectors",
    "opportunity_agent.integrations",
    "opportunity_agent.persistence",
    "opportunity_agent.messaging",
    "opportunity_agent.scheduling",
    "opportunity_agent.observability",
    "opportunity_agent.configuration",
    "opportunity_agent.bootstrap",
}


def test_application_imports_only_domain_and_application_agent_modules() -> None:
    application_root = Path(__file__).parents[2] / "src" / "opportunity_agent" / "application"
    violations: list[str] = []

    for source_file in application_root.rglob("*.py"):
        tree = ast.parse(source_file.read_text(encoding="utf-8"), filename=str(source_file))
        for node in ast.walk(tree):
            imported: list[str] = []
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

            for module in imported:
                root = module.split(".", maxsplit=1)[0]
                forbidden_agent_import = any(
                    module == forbidden or module.startswith(f"{forbidden}.")
                    for forbidden in FORBIDDEN_AGENT_MODULES
                )
                cross_layer_import = module.startswith("opportunity_agent.") and not (
                    module == "opportunity_agent.domain"
                    or module.startswith("opportunity_agent.domain.")
                    or module == "opportunity_agent.application"
                    or module.startswith("opportunity_agent.application.")
                )
                if root in FORBIDDEN_ROOTS or forbidden_agent_import or cross_layer_import:
                    violations.append(f"{source_file}: forbidden import {module}")

    assert not violations, "Application dependency boundary violated:\n" + "\n".join(violations)
