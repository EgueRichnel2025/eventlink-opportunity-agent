"""Metadata checks for durable job-history persistence mappings."""

from opportunity_agent.persistence.models import Base, JobExecutionEventModel, JobRunModel


def test_job_history_models_register_expected_tables() -> None:
    assert JobRunModel.__tablename__ == "job_runs"
    assert JobExecutionEventModel.__tablename__ == "job_execution_events"
    assert "job_runs" in Base.metadata.tables
    assert "job_execution_events" in Base.metadata.tables


def test_job_history_run_has_operational_not_business_fields() -> None:
    columns = set(JobRunModel.__table__.columns.keys())

    assert {
        "job_id",
        "job_type",
        "trigger_type",
        "status",
        "attempt_count",
        "last_event_sequence",
        "created_at",
        "updated_at",
    } <= columns
    assert "opportunity_title" not in columns
    assert "applicant_profile" not in columns


def test_job_history_events_are_sequenced_and_reference_the_parent_run() -> None:
    table = JobExecutionEventModel.__table__
    columns = set(table.columns.keys())
    unique_constraints = {
        tuple(constraint.columns.keys())
        for constraint in table.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    foreign_keys = {fk.parent.name: fk.target_fullname for fk in table.foreign_keys}

    assert {"event_id", "job_id", "sequence", "event_type", "occurred_at"} <= columns
    assert ("job_id", "sequence") in unique_constraints
    assert foreign_keys["job_id"] == "job_runs.job_id"
