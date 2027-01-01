"""Offline HTTP-contract tests for the public ANPE SIC@ partner-offer adapter."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.integrations.anpe_sica_api_connector import (
    AnpeSicaApiConnector,
    _description_excerpt,
)

SOURCE_ID = new_entity_id()


def offer(
    offer_id: int,
    *,
    reference: str | None = None,
    title: str | None = None,
) -> dict[str, object]:
    return {
        "id": offer_id,
        "reference": reference or f"REF-{offer_id}",
        "intitule": title or f"Offer {offer_id}",
        "entreprise": "Example Partner",
        "status": "PUBLIE",
        "dateEch": "2027-01-15T12:00:00",
        "dateDebutPub": "2026-12-01T10:00:00",
        "nombre": 2,
        "ageMin": 18,
        "ageMax": 35,
        "niveaus": [{"nom": "Licence"}],
        "domaines": [{"nom": "Informatique"}],
    }


def detail(
    offer_id: int,
    *,
    reference: str | None = None,
    title: str | None = None,
) -> dict[str, object]:
    return {
        **offer(offer_id, reference=reference, title=title),
        "descriptionTache": (
            "<p>Concevoir des outils numériques.</p>"
            "<script>do not retain this script</script>"
            "<p>Collaborer avec l'équipe.</p>"
        ),
        "tachesEtResponsabilites": "<p>Suivre les livrables.</p>",
        "commune": {"nom": "Cotonou"},
        "departement": {"nom": "Littoral"},
        "nature": {"description": "Contrat à durée déterminée"},
        "annExp": 2,
        "uniteExperience": "ANS",
        "lastModifiedDate": "2026-12-02T11:00:00",
        "email": "private-contact@example.test",
        "phone": "+22900000000",
        "urlImage": "/private-attachment.pdf",
        "lienCandidature": "https://partner.example.test/apply",
    }


def page(items: list[dict[str, object]], *, page_number: int = 0, total: int | None = None):
    return {
        "content": items,
        "number": page_number,
        "size": len(items),
        "totalElements": len(items) if total is None else total,
    }


def make_connector(handler, *, max_results: int = 2):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = AnpeSicaApiConnector(
        source_id=SOURCE_ID,
        max_results_per_discovery=max_results,
        http_client=client,
    )
    return connector, client


@pytest.mark.asyncio
async def test_discovery_fetches_public_list_and_bounded_detail_then_maps_attributed_metadata():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "GET"
        assert request.url.host == "sica-api.anpe.bj"
        assert request.headers["accept"] == "application/json"
        assert "authorization" not in request.headers
        if request.url.path.endswith("/offresExternes/published"):
            assert request.url.params["page"] == "0"
            assert request.url.params["size"] == "2"
            return httpx.Response(
                200,
                headers={"content-type": "application/json; charset=utf-8"},
                json=page([offer(36166, title="Chargé de projet")], total=1),
            )
        if request.url.path.endswith("/offresExternes/pushised/one/36166"):
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=detail(36166, title="Chargé de projet"),
            )
        raise AssertionError(f"Unexpected request: {request.url}")

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
    finally:
        await client.aclose()

    assert len(requests) == 2
    assert result.source_id == SOURCE_ID
    assert result.content_type == "application/json"
    assert result.bytes_received > 0
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "36166"
    assert item.identity.canonical_url == "https://sica.anpe.bj/portail-offre-details/36166"
    assert item.provenance.original_url == item.identity.canonical_url
    assert item.provenance.connector_id == "anpe-sica-partner-offers-api-v1"
    assert item.author_label == "ANPE Bénin — SIC@"
    assert item.language is not None and str(item.language) == "fr"
    assert item.published_at == date(2026, 12, 1)
    assert item.source_updated_at == date(2026, 12, 2)

    metadata = json.loads(item.snippet or "{}")
    assert metadata["publisher_responsibility"] == "partner_author"
    assert metadata["employer"] == "Example Partner"
    assert metadata["application_deadline"] == "2027-01-15T12:00:00"
    assert metadata["education_levels"] == ["Licence"]
    assert metadata["professional_fields"] == ["Informatique"]
    assert metadata["department"] == "Littoral"
    assert metadata["commune"] == "Cotonou"
    assert metadata["experience"] == "2 ans"
    assert metadata["description_excerpt"] == (
        "Concevoir des outils numériques. Collaborer avec l'équipe."
    )
    assert "private-contact@example.test" not in item.snippet
    assert "+22900000000" not in item.snippet
    assert "private-attachment.pdf" not in item.snippet
    assert "partner.example.test/apply" not in item.snippet
    assert "responsabilité de leurs auteurs" in metadata["required_attribution"]
    assert item.completeness.missing_fields == frozenset()


@pytest.mark.asyncio
async def test_pagination_uses_stable_page_offsets_and_fingerprints():
    seen_pages: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/offresExternes/published"):
            page_number = request.url.params["page"]
            seen_pages.append(page_number)
            results = [offer(3), offer(2)] if page_number == "0" else [offer(1)]
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=page(results, page_number=int(page_number), total=3),
            )
        offer_id = int(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=detail(offer_id),
        )

    connector, client = make_connector(handler)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
        second = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                start_record_num=2,
                previous_page_fingerprint=first.pagination.page_fingerprint,
            )
        )
    finally:
        await client.aclose()

    assert seen_pages == ["0", "1"]
    assert first.pagination is not None
    assert first.pagination.next_start_record_num == 2
    assert first.pagination.page_size == 2
    assert second.pagination is not None
    assert second.pagination.next_start_record_num == 0
    assert second.pagination.page_size == 1
    assert first.pagination.query_fingerprint == second.pagination.query_fingerprint
    assert [item.identity.external_item_id for item in second.items] == ["1"]


@pytest.mark.asyncio
async def test_missing_detail_falls_back_to_public_listing_metadata():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/offresExternes/published"):
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=page([offer(12)], total=1),
            )
        return httpx.Response(404, headers={"content-type": "application/json"}, json={})

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
    finally:
        await client.aclose()

    assert len(result.items) == 1
    metadata = json.loads(result.items[0].snippet or "{}")
    assert metadata["detail_available"] is False
    assert metadata["employer"] == "Example Partner"
    assert metadata["description_excerpt"] is None


@pytest.mark.asyncio
async def test_health_check_is_a_single_bounded_listing_request():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/offresExternes/published")
        assert dict(request.url.params) == {"page": "0", "size": "1"}
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=page([], total=0),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()

    assert connector.health_operation.value == "DISCOVER"
    assert connector.health_purpose == "opportunity_discovery"
    assert result.content_type == "application/json"
    assert result.bytes_received > 0


@pytest.mark.asyncio
async def test_publication_status_is_not_converted_to_an_open_application_status():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/offresExternes/published"):
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=page([offer(7)], total=1),
            )
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={**detail(7), "status": "PUBLIE"},
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
    finally:
        await client.aclose()

    metadata = json.loads(result.items[0].snippet or "{}")
    assert metadata["publication_status"] == "PUBLIE"
    assert "ne prouve pas" in metadata["data_limitations"][1]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_code", "expected_status"),
    [
        (403, "ANPE_SICA_AUTHORIZATION_REQUIRED", OperationalStatus.AUTH_REQUIRED),
        (429, "ANPE_SICA_RATE_LIMITED", OperationalStatus.RATE_LIMITED),
        (503, "ANPE_SICA_SERVER_UNAVAILABLE", OperationalStatus.UNAVAILABLE),
    ],
)
async def test_http_errors_are_reported_with_operational_status(
    status_code: int,
    expected_code: str,
    expected_status: OperationalStatus,
):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, headers={"content-type": "application/json"}, json={})

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == expected_code
    assert captured.value.operational_status is expected_status


@pytest.mark.asyncio
async def test_redirects_are_rejected_without_following_external_location():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            302,
            headers={"location": "https://attacker.example/collect"},
        )

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == "ANPE_SICA_CONTENT_TYPE_INVALID"
    assert len(requests) == 1
    assert requests[0].url.host == "sica-api.anpe.bj"


@pytest.mark.asyncio
async def test_invalid_page_and_page_with_no_rows_before_total_fail_closed():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=page([], page_number=0, total=4),
        )

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2))
    finally:
        await client.aclose()

    assert captured.value.code == "ANPE_SICA_EMPTY_PAGE_BEFORE_TOTAL"


@pytest.mark.asyncio
async def test_connector_rejects_unaligned_cursor_and_result_limits():
    connector, client = make_connector(lambda _request: httpx.Response(500), max_results=2)
    try:
        with pytest.raises(ValueError, match="aligned"):
            await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=2,
                    start_record_num=1,
                )
            )
    finally:
        await client.aclose()

    with pytest.raises(ValueError, match="between 1 and 10"):
        AnpeSicaApiConnector(source_id=SOURCE_ID, max_results_per_discovery=11)


def test_description_excerpt_masks_emails_and_labelled_phone_numbers():
    excerpt = _description_excerpt("<p>Contact : +229 97 00 00 00 / contact@example.test</p>")
    assert excerpt == ("[numéro de téléphone masqué][adresse e-mail masquée]")


@pytest.mark.asyncio
async def test_partial_provider_page_before_reported_total_is_rejected():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/offresExternes/published"):
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=page([offer(1)], total=4),
            )
        raise AssertionError("Details must not be requested for an inconsistent page.")

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2))
    finally:
        await client.aclose()

    assert captured.value.code == "ANPE_SICA_PARTIAL_PAGE_BEFORE_TOTAL"
