"""FastAPI modular monolith skeleton, OpenAPI schema, and contract boundary tests."""

import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

from sip_platform.api.app import create_app
from sip_platform.core.layers import DOMAIN_REGISTRY, DataLayer, get_domain_descriptor
from sip_platform.domains.ai_research.service import AIResearchService
from sip_platform.domains.market_data.adapters.base import SyntheticFixtureAdapter
from sip_platform.domains.market_data.contracts import PermittedUse
from sip_platform.domains.portfolio.contracts import CostBasisMethod
from sip_platform.domains.portfolio.service import PortfolioService
from sip_platform.domains.technicals.service import TechnicalsService
from sip_platform.shared_finance.provenance import FreshnessTier

_ACTIVE_DOMAINS = {"accounts_ops", "instruments"}


class TestApiSkeleton(unittest.TestCase):
    """Verify FastAPI skeleton wiring, domain endpoints, OpenAPI uniqueness, and safe defaults."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(create_app())

    def test_health_endpoint(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["display_timezone"], "Asia/Kolkata")
        self.assertEqual(payload["domain_count"], 12)

    def test_domains_registry_endpoint(self) -> None:
        response = self.client.get("/api/v1/domains")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["data_layers"], [layer.value for layer in DataLayer])
        self.assertEqual(
            [item["key"] for item in payload["domains"]],
            [d.key for d in DOMAIN_REGISTRY],
        )

    def test_each_domain_status_endpoint_and_404_invalid(self) -> None:
        for descriptor in DOMAIN_REGISTRY:
            resp = self.client.get(f"/api/v1/{descriptor.key}/status")
            self.assertEqual(resp.status_code, 200, msg=f"Failed domain status: {descriptor.key}")
            data = resp.json()
            self.assertEqual(data["domain"], descriptor.key)
            expected_status = "active" if descriptor.key in _ACTIVE_DOMAINS else "skeleton"
            self.assertEqual(data["status"], expected_status)

        missing_resp = self.client.get("/api/v1/nonexistent_domain/status")
        self.assertEqual(missing_resp.status_code, 404)
        with self.assertRaises(KeyError):
            get_domain_descriptor("nonexistent_domain")

    def test_openapi_schema_has_unique_operation_ids(self) -> None:
        resp = self.client.get("/openapi.json")
        self.assertEqual(resp.status_code, 200)
        schema = resp.json()
        operation_ids: list[str] = []
        for path_item in schema["paths"].values():
            for method_obj in path_item.values():
                if isinstance(method_obj, dict) and "operationId" in method_obj:
                    operation_ids.append(method_obj["operationId"])
        self.assertEqual(len(operation_ids), len(set(operation_ids)))
        self.assertGreaterEqual(len(operation_ids), 14)

    def test_domain_skeleton_defaults_and_non_fabricated_stubs(self) -> None:
        policy = AIResearchService().default_context_policy()
        self.assertFalse(policy.allow_private_portfolio_data)
        self.assertFalse(policy.allow_private_journal_data)

        self.assertEqual(PortfolioService().get_cost_basis_method(), CostBasisMethod.FIFO)

        synthetic_meta = SyntheticFixtureAdapter().source_metadata()
        self.assertEqual(synthetic_meta.freshness_tier, FreshnessTier.SYNTHETIC)
        self.assertEqual(synthetic_meta.permitted_use, PermittedUse.SYNTHETIC_DEV)

        with self.assertRaises(NotImplementedError):
            TechnicalsService().compute_series(uuid4(), "sma", 20)


if __name__ == "__main__":
    unittest.main()
