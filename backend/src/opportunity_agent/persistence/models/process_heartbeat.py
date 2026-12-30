"""Short-lived operational heartbeat rows for background service processes."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class ProcessHeartbeatModel(Base):
    """Last known liveness for one worker or scheduler process instance."""

    __tablename__ = "process_heartbeats"
    __table_args__ = (
        CheckConstraint(
            "role IN ('worker', 'scheduler')",
            name="ck_process_heartbeats_role",
        ),
        CheckConstraint("pid > 0", name="ck_process_heartbeats_pid_positive"),
        CheckConstraint(
            "stopped_at IS NULL OR stopped_at >= started_at",
            name="ck_process_heartbeats_stopped_after_started",
        ),
        Index("ix_process_heartbeats_role_last_seen", "role", "last_heartbeat_at"),
        Index("ix_process_heartbeats_stopped_at", "stopped_at"),
    )

    process_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    service_name: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    pid: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


__all__ = ["ProcessHeartbeatModel"]
