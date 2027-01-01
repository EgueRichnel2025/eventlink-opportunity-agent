"""Structural checks for the linear Alembic migration history."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_migration_graph_has_one_head_after_controlled_purge_revision() -> None:
    backend_root = Path(__file__).resolve().parents[3]
    config = Config(str(backend_root / "alembic.ini"))
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == ["0034_himalayas_listing_status_tracking"]

    merge = script.get_revision("0017_merge_official_page_reviews_and_match_resolution")
    assert merge is not None
    assert merge.down_revision == (
        "0011_official_page_reviews",
        "0016_match_resolution_evidence_wakeups",
    )

    expected_chain = {
        "0020_match_resolution_acquisition_rotation": "0019_match_resolution_acquisition_attempts",
        "0021_opportunity_validation_assessments": "0020_match_resolution_acquisition_rotation",
        "0022_source_field_authority_grants": "0021_opportunity_validation_assessments",
        "0023_opportunity_validation_profiles": "0022_source_field_authority_grants",
        "0024_bind_validation_assessments_to_profiles": "0023_opportunity_validation_profiles",
        "0025_source_item_validation_assessments": "0024_bind_validation_assessments_to_profiles",
        "0026_source_item_deduplication_decisions": "0025_source_item_validation_assessments",
        "0027_job_execution_history": "0026_source_item_deduplication_decisions",
        "0028_job_event_context": "0027_job_execution_history",
        "0029_job_history_append_only_events": "0028_job_event_context",
        "0030_process_heartbeats": "0029_job_history_append_only_events",
        "0031_job_history_controlled_purge": "0030_process_heartbeats",
        "0032_opaque_source_discovery_cursor_tokens": "0031_job_history_controlled_purge",
        "0033_jobicy_listing_status_tracking": "0032_opaque_source_discovery_cursor_tokens",
        "0034_himalayas_listing_status_tracking": "0033_jobicy_listing_status_tracking",
    }
    for revision_id, expected_parent in expected_chain.items():
        revision = script.get_revision(revision_id)
        assert revision is not None
        assert revision.down_revision == expected_parent
