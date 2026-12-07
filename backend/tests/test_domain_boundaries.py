"""AST-verified modular monolith boundary and frontend/backend parity tests (SIP-17 / B1)."""

import ast
import pathlib
import unittest

from sip_platform.core.layers import DOMAIN_REGISTRY

BACKEND_SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "sip_platform"
FRONTEND_DOMAINS = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "domains"


def _extract_imports(source: str) -> list[str]:
    tree = ast.parse(source)
    targets: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            targets.append(node.module)
    return targets


def _find_boundary_violations(module_name: str, source: str) -> list[str]:
    """Check one module's Python source against ADR-002 modular monolith dependency rules."""
    violations: list[str] = []
    parts = module_name.split(".")
    is_core_or_shared = len(parts) >= 2 and parts[1] in {"core", "shared_finance"}
    current_domain = parts[2] if len(parts) >= 3 and parts[1] == "domains" else None

    for imp in _extract_imports(source):
        if not imp.startswith("sip_platform"):
            continue
        imp_parts = imp.split(".")

        # Rule 1: core and shared_finance must never depend upward on domains or api.
        if is_core_or_shared and len(imp_parts) >= 2 and imp_parts[1] in {"domains", "api"}:
            violations.append(f"{module_name} imports upper layer {imp}")

        # Rule 2: no domain or api module may import another package's adapters directly.
        if "adapters" in imp_parts:
            adapter_owner = (
                imp_parts[2] if len(imp_parts) >= 4 and imp_parts[1] == "domains" else None
            )
            if current_domain is None or adapter_owner != current_domain:
                violations.append(f"{module_name} imports private adapters {imp}")

        # Rule 3: cross-domain imports target ONLY public package or contracts.py.
        if (
            current_domain is not None
            and len(imp_parts) >= 3
            and imp_parts[1] == "domains"
            and imp_parts[2] not in {current_domain, "_base"}
        ):
            target_sub = imp_parts[3] if len(imp_parts) >= 4 else None
            if target_sub not in {None, "contracts"}:
                violations.append(f"{module_name} crosses internal boundary via {imp}")

    return violations


class TestDomainBoundaries(unittest.TestCase):
    """Verify domain layout, cross-domain AST rules, and backend-frontend parity."""

    def test_all_registered_domains_have_required_modules(self) -> None:
        self.assertEqual(len(DOMAIN_REGISTRY), 12)
        domains_dir = BACKEND_SRC / "domains"
        expected_files = ("__init__.py", "contracts.py", "service.py", "router.py")

        for descriptor in DOMAIN_REGISTRY:
            domain_path = domains_dir / descriptor.key
            self.assertTrue(domain_path.is_dir(), f"Missing domain directory: {descriptor.key}")
            for filename in expected_files:
                self.assertTrue(
                    (domain_path / filename).is_file(),
                    f"Missing {filename} in domain {descriptor.key}",
                )
            adapters_dir = domain_path / "adapters"
            self.assertEqual(
                adapters_dir.is_dir(),
                descriptor.has_external_adapters,
                f"Unexpected adapters folder state for {descriptor.key}",
            )

    def test_frontend_domains_match_backend_registry(self) -> None:
        backend_keys = sorted(d.key for d in DOMAIN_REGISTRY)
        frontend_keys = sorted(
            p.name for p in FRONTEND_DOMAINS.iterdir() if p.is_dir() and (p / "index.ts").is_file()
        )
        self.assertEqual(frontend_keys, backend_keys)

    def test_no_architecture_boundary_violations_in_codebase(self) -> None:
        all_violations: list[str] = []
        for py_file in sorted(BACKEND_SRC.rglob("*.py")):
            rel = py_file.relative_to(BACKEND_SRC.parent).with_suffix("")
            module_name = ".".join(rel.parts)
            source = py_file.read_text(encoding="utf-8")
            all_violations.extend(_find_boundary_violations(module_name, source))
        self.assertEqual(all_violations, [])

    def test_boundary_checker_rejects_illegal_cross_domain_and_adapter_imports(self) -> None:
        illegal_service_import = (
            "from sip_platform.domains.portfolio.service import PortfolioService\n"
        )
        self.assertTrue(
            _find_boundary_violations(
                "sip_platform.domains.screener.service", illegal_service_import
            )
        )

        illegal_adapter_import = (
            "from sip_platform.domains.market_data.adapters.base import ProviderAdapter\n"
        )
        self.assertTrue(
            _find_boundary_violations(
                "sip_platform.domains.screener.router", illegal_adapter_import
            )
        )

        illegal_upward_import = (
            "from sip_platform.domains.instruments.contracts import InstrumentContract\n"
        )
        self.assertTrue(
            _find_boundary_violations(
                "sip_platform.shared_finance.decimals", illegal_upward_import
            )
        )

        allowed_contract_import = (
            "from sip_platform.domains.instruments.contracts import InstrumentContract\n"
        )
        self.assertEqual(
            _find_boundary_violations(
                "sip_platform.domains.portfolio.service", allowed_contract_import
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
