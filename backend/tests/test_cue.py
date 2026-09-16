"""The declarative CUE schema layer.

These tests run only when a `cue` binary is available (DMP_CUE_BIN or PATH);
the layer is optional by design, so its absence must never break the suite.
"""

from __future__ import annotations

import copy

import pytest

from app.schemas.descriptor import Descriptor
from app.services import cueschema
from app.services.policies import PolicyContext, evaluate

pytestmark = pytest.mark.skipif(
    not cueschema.cue_available(), reason="cue binary not installed"
)

VALID = {
    "apiVersion": "dataproduct.dmp.io/v1",
    "kind": "DataProduct",
    "metadata": {
        "name": "customer-360", "domain": "sales", "version": "1.0.0",
        "owner": "user:alice", "email": "sales@acme.io", "maturity": "strategic",
        "description": "A complete, deduplicated view of every customer we serve.",
        "tags": ["customer"],
    },
    "spec": {
        "components": [
            {"name": "store", "kind": "storage", "technology": "delta-lake",
             "description": "Owned storage."},
            {"name": "snapshot", "kind": "outputport", "technology": "snowflake",
             "description": "The public interface.",
             "dataContract": {
                 "endpoint": "snowflake://ANALYTICS/SALES/CUSTOMER",
                 "termsAndConditions": "Internal use only.",
                 "schema": [
                     {"name": "customer_id", "dataType": "string", "description": "Key."},
                     {"name": "email", "dataType": "string", "pii": True,
                      "classification": "confidential", "description": "Contact."},
                 ],
                 "SLA": {"timeliness": "2 hours", "upTime": "99.9%"},
             }},
            {"name": "quality", "kind": "observability",
             "technology": "great-expectations", "description": "Checks.",
             "specific": {"monitors": "snapshot"}},
        ],
        "dependsOn": [],
    },
}


def test_a_valid_descriptor_conforms():
    assert cueschema.validate_descriptor(VALID) == []


def test_an_invalid_name_is_a_violation():
    document = copy.deepcopy(VALID)
    document["metadata"]["name"] = "Not A Slug"
    violations = cueschema.validate_descriptor(document)
    assert violations and any("name" in v for v in violations)


def test_personal_data_may_not_stay_internal():
    document = copy.deepcopy(VALID)
    document["spec"]["components"][1]["dataContract"]["schema"][1]["classification"] = "internal"
    violations = cueschema.validate_descriptor(document)
    assert violations and any("classification" in v for v in violations)


def test_an_output_port_must_publish_a_contract():
    document = copy.deepcopy(VALID)
    del document["spec"]["components"][1]["dataContract"]
    violations = cueschema.validate_descriptor(document)
    assert violations and any("dataContract" in v for v in violations)


def test_the_policy_engine_surfaces_cue_violations_as_findings():
    document = copy.deepcopy(VALID)
    document["metadata"]["version"] = "1.0.0"
    document["spec"]["components"][1]["dataContract"]["schema"][1]["classification"] = "public"
    descriptor = Descriptor.model_validate(document)
    # Pydantic sam po sebi dozvoljava pii+public kolonu na nivou tipa...
    report = evaluate(PolicyContext(descriptor=descriptor))
    # ...ali je deklarativna šema prijavljuje kao blokirajući nalaz
    assert any(f.policy_id == "schema-declarative" for f in report.errors)


def test_seeded_products_conform(client, auth):
    """Every descriptor the platform itself produces must satisfy the schema."""
    headers = auth("alice")
    created = client.post("/api/dataproducts", json={
        "templateId": "dataproduct-standard",
        "values": {
            "name": "cue-check", "displayName": "CUE Check", "domain": "sales",
            "description": "A product created only to verify the declarative schema layer.",
            "email": "a@acme.io", "maturity": "tactical", "informationSLA": "24h",
            "tags": [],
        },
    }, headers=headers)
    assert created.status_code == 201, created.text
    report = client.post(f"/api/dataproducts/{created.json()['id']}/validate", headers=headers).json()
    assert "schema-declarative" not in [f["policyId"] for f in report["findings"]]
