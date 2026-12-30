"""Add immutable purge evidence and a privileged archive-gated Job History purge.

Revision ID: 0031_job_history_controlled_purge
Revises: 0030_process_heartbeats
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0031_job_history_controlled_purge"
down_revision: str | None = "0030_process_heartbeats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FUNCTION_SIGNATURE = (
    "public.purge_job_history_batch(uuid,text,text,text,timestamptz,uuid[],integer,integer)"
)


def upgrade() -> None:
    """Create an append-only purge ledger and gate both table DELETE paths."""
    op.create_table(
        "job_history_purge_batches",
        sa.Column("purge_batch_id", sa.Uuid(), nullable=False),
        sa.Column("archive_sha256", sa.Text(), nullable=False),
        sa.Column("restore_database_name", sa.Text(), nullable=False),
        sa.Column("restore_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operator_label", sa.Text(), nullable=False),
        sa.Column("database_principal", sa.Text(), nullable=False),
        sa.Column("purged_job_count", sa.Integer(), nullable=False),
        sa.Column("purged_event_count", sa.Integer(), nullable=False),
        sa.Column(
            "purged_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
        sa.CheckConstraint("archive_sha256 ~ '^[0-9a-f]{64}$'", name="ck_job_history_purge_sha256"),
        sa.CheckConstraint(
            "length(trim(restore_database_name)) BETWEEN 1 AND 120",
            name="ck_job_history_purge_restore_db",
        ),
        sa.CheckConstraint(
            "length(trim(operator_label)) BETWEEN 1 AND 120",
            name="ck_job_history_purge_operator",
        ),
        sa.CheckConstraint(
            "length(trim(database_principal)) BETWEEN 1 AND 120",
            name="ck_job_history_purge_principal",
        ),
        sa.CheckConstraint(
            "purged_job_count > 0 AND purged_event_count >= 0",
            name="ck_job_history_purge_counts",
        ),
        sa.PrimaryKeyConstraint("purge_batch_id", name="pk_job_history_purge_batches"),
    )
    op.execute("REVOKE ALL ON TABLE public.job_history_purge_batches FROM PUBLIC")
    op.execute(
        """
        CREATE FUNCTION public.prevent_job_history_purge_batch_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'job history purge evidence is append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_job_history_purge_batches_append_only
        BEFORE UPDATE OR DELETE ON public.job_history_purge_batches
        FOR EACH ROW EXECUTE FUNCTION public.prevent_job_history_purge_batch_mutation()
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.purge_job_history_batch(
            p_purge_batch_id uuid,
            p_archive_sha256 text,
            p_restore_database_name text,
            p_operator_label text,
            p_restore_verified_at timestamptz,
            p_job_ids uuid[],
            p_expected_job_count integer,
            p_expected_event_count integer
        )
        RETURNS TABLE(purged_job_count integer, purged_event_count integer)
        LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_function_owner text;
            v_job_count integer;
            v_event_count integer;
            v_external_child_count integer;
            v_unsafe_relation_count integer;
            v_deleted_jobs integer;
            v_deleted_events integer;
        BEGIN
            IF p_purge_batch_id IS NULL
                OR p_archive_sha256 IS NULL OR p_archive_sha256 !~ '^[0-9a-f]{64}$'
                OR p_restore_database_name IS NULL
                OR p_restore_database_name = current_database()
                OR p_restore_database_name !~ '(_restore|_restore_test)$'
                OR p_operator_label IS NULL
                OR length(trim(p_operator_label)) NOT BETWEEN 1 AND 120
                OR p_restore_verified_at IS NULL
                OR p_restore_verified_at > clock_timestamp() + interval '1 minute'
                OR p_restore_verified_at < clock_timestamp() - interval '15 minutes'
                OR p_job_ids IS NULL OR cardinality(p_job_ids) = 0
                OR cardinality(p_job_ids) > 5000
                OR array_position(p_job_ids, NULL) IS NOT NULL
                OR p_expected_job_count <> cardinality(p_job_ids)
                OR p_expected_event_count < 0
            THEN
                RAISE EXCEPTION 'invalid or stale Job History purge authorization'
                    USING ERRCODE = '22023';
            END IF;

            SELECT pg_get_userbyid(proc.proowner)
            INTO v_function_owner
            FROM pg_catalog.pg_proc AS proc
            WHERE proc.oid = pg_catalog.to_regprocedure(
                'public.purge_job_history_batch(uuid,text,text,text,timestamptz,uuid[],integer,integer)'
            );
            IF v_function_owner IS NULL OR current_user <> v_function_owner THEN
                RAISE EXCEPTION 'Job History purge must execute as its dedicated function owner'
                    USING ERRCODE = '42501';
            END IF;

            SELECT count(DISTINCT requested.job_id)::integer
            INTO v_job_count
            FROM unnest(p_job_ids) AS requested(job_id);
            IF v_job_count <> cardinality(p_job_ids) THEN
                RAISE EXCEPTION 'purge request contains duplicate job identifiers'
                    USING ERRCODE = '22023';
            END IF;

            -- Lock projections first; event writers and FK inserts serialize on these rows.
            PERFORM runs.job_id
            FROM public.job_runs AS runs
            WHERE runs.job_id = ANY (p_job_ids)
            ORDER BY runs.job_id
            FOR UPDATE;

            -- Freeze external parent status while the selected child is being purged.
            PERFORM parent.job_id
            FROM public.job_runs AS parent
            WHERE parent.job_id IN (
                SELECT runs.parent_job_id
                FROM public.job_runs AS runs
                WHERE runs.job_id = ANY (p_job_ids)
                  AND runs.parent_job_id IS NOT NULL
                  AND NOT (runs.parent_job_id = ANY (p_job_ids))
            )
            ORDER BY parent.job_id
            FOR SHARE;

            SELECT count(*)::integer
            INTO v_job_count
            FROM public.job_runs AS runs
            WHERE runs.job_id = ANY (p_job_ids)
              AND runs.status IN (
                'succeeded', 'partially_succeeded', 'failed', 'cancelled', 'expired'
              )
              AND runs.finished_at IS NOT NULL
              AND runs.finished_at < clock_timestamp() - interval '90 days';
            IF v_job_count <> p_expected_job_count THEN
                RAISE EXCEPTION 'jobs are missing, non-terminal, or younger than 90 days'
                    USING ERRCODE = '55000';
            END IF;

            SELECT count(*)::integer
            INTO v_unsafe_relation_count
            FROM public.job_runs AS runs
            WHERE runs.job_id = ANY (p_job_ids)
              AND (
                EXISTS (
                    SELECT 1 FROM public.job_runs AS child
                    WHERE child.parent_job_id = runs.job_id
                      AND child.status NOT IN (
                        'succeeded', 'partially_succeeded', 'failed', 'cancelled', 'expired'
                      )
                )
                OR EXISTS (
                    SELECT 1 FROM public.job_runs AS parent
                    WHERE parent.job_id = runs.parent_job_id
                      AND parent.status NOT IN (
                        'succeeded', 'partially_succeeded', 'failed', 'cancelled', 'expired'
                      )
                )
              );
            IF v_unsafe_relation_count <> 0 THEN
                RAISE EXCEPTION 'jobs with active parent or child relationships cannot be purged'
                    USING ERRCODE = '55000';
            END IF;

            SELECT count(*)::integer
            INTO v_external_child_count
            FROM public.job_runs AS child
            WHERE child.parent_job_id = ANY (p_job_ids)
              AND NOT (child.job_id = ANY (p_job_ids));
            IF v_external_child_count <> 0 THEN
                RAISE EXCEPTION 'purge batch would detach child jobs outside the archive'
                    USING ERRCODE = '55000';
            END IF;

            SELECT count(*)::integer
            INTO v_event_count
            FROM public.job_execution_events AS events
            WHERE events.job_id = ANY (p_job_ids);
            IF v_event_count <> p_expected_event_count THEN
                RAISE EXCEPTION 'event count differs from the verified archive'
                    USING ERRCODE = '55000';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM public.job_runs AS runs
                CROSS JOIN LATERAL (
                    SELECT count(*)::integer AS event_count,
                           min(events.sequence) AS first_sequence,
                           max(events.sequence) AS last_sequence
                    FROM public.job_execution_events AS events
                    WHERE events.job_id = runs.job_id
                ) AS timeline
                WHERE runs.job_id = ANY (p_job_ids)
                  AND (
                    timeline.event_count <> runs.last_event_sequence
                    OR (runs.last_event_sequence > 0 AND (
                        timeline.first_sequence <> 1
                        OR timeline.last_sequence <> runs.last_event_sequence
                    ))
                  )
            ) THEN
                RAISE EXCEPTION 'one or more job timelines are incomplete'
                    USING ERRCODE = '55000';
            END IF;

            INSERT INTO public.job_history_purge_batches (
                purge_batch_id, archive_sha256, restore_database_name,
                restore_verified_at, operator_label, database_principal,
                purged_job_count, purged_event_count
            ) VALUES (
                p_purge_batch_id, p_archive_sha256, p_restore_database_name,
                p_restore_verified_at, trim(p_operator_label), session_user,
                p_expected_job_count, p_expected_event_count
            );

            PERFORM set_config(
                'eventlink.job_history_purge_batch_id', p_purge_batch_id::text, true
            );

            DELETE FROM public.job_execution_events AS events
            WHERE events.job_id = ANY (p_job_ids);
            GET DIAGNOSTICS v_deleted_events = ROW_COUNT;

            DELETE FROM public.job_runs AS runs
            WHERE runs.job_id = ANY (p_job_ids);
            GET DIAGNOSTICS v_deleted_jobs = ROW_COUNT;

            IF v_deleted_jobs <> p_expected_job_count
                OR v_deleted_events <> p_expected_event_count
            THEN
                RAISE EXCEPTION 'purge row counts changed; transaction rolled back'
                    USING ERRCODE = '40001';
            END IF;

            purged_job_count := v_deleted_jobs;
            purged_event_count := v_deleted_events;
            RETURN NEXT;
        END;
        $$
        """
    )
    op.execute(f"REVOKE ALL ON FUNCTION {_FUNCTION_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_FUNCTION_SIGNATURE} TO CURRENT_USER")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.prevent_job_execution_event_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            v_batch_id text;
            v_function_owner text;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                v_batch_id := current_setting('eventlink.job_history_purge_batch_id', true);
                SELECT pg_get_userbyid(proc.proowner)
                INTO v_function_owner
                FROM pg_catalog.pg_proc AS proc
                WHERE proc.oid = pg_catalog.to_regprocedure(
                    'public.purge_job_history_batch(uuid,text,text,text,timestamptz,uuid[],integer,integer)'
                );
                IF v_batch_id IS NOT NULL
                    AND v_function_owner IS NOT NULL
                    AND current_user = v_function_owner
                    AND EXISTS (
                        SELECT 1 FROM public.job_history_purge_batches AS batches
                        WHERE batches.purge_batch_id = v_batch_id::uuid
                    )
                THEN
                    RETURN OLD;
                END IF;
            END IF;
            RAISE EXCEPTION 'job execution events are append-only; use the audited purge function'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.prevent_job_run_deletion()
        RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            v_batch_id text;
            v_function_owner text;
        BEGIN
            v_batch_id := current_setting('eventlink.job_history_purge_batch_id', true);
            SELECT pg_get_userbyid(proc.proowner)
            INTO v_function_owner
            FROM pg_catalog.pg_proc AS proc
            WHERE proc.oid = pg_catalog.to_regprocedure(
                'public.purge_job_history_batch(uuid,text,text,text,timestamptz,uuid[],integer,integer)'
            );
            IF v_batch_id IS NOT NULL
                AND v_function_owner IS NOT NULL
                AND current_user = v_function_owner
                AND EXISTS (
                    SELECT 1 FROM public.job_history_purge_batches AS batches
                    WHERE batches.purge_batch_id = v_batch_id::uuid
                )
            THEN
                RETURN OLD;
            END IF;
            RAISE EXCEPTION 'job runs may only be removed by the audited purge function'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_job_runs_controlled_delete
        BEFORE DELETE ON public.job_runs
        FOR EACH ROW EXECUTE FUNCTION public.prevent_job_run_deletion()
        """
    )
    op.execute(
        """
        COMMENT ON TABLE public.job_history_purge_batches IS
        'Append-only evidence for archive-verified and separately restored Job History purges.'
        """
    )


def downgrade() -> None:
    """Retain immutable purge evidence and refuse downgrade after any purge."""
    connection = op.get_bind()
    count = connection.execute(
        sa.text("SELECT count(*) FROM public.job_history_purge_batches")
    ).scalar_one()
    if count:
        raise RuntimeError(
            "Cannot downgrade: immutable Job History purge evidence must be retained."
        )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.prevent_job_execution_event_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'job execution events are append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_job_runs_controlled_delete ON public.job_runs")
    op.execute("DROP FUNCTION IF EXISTS public.prevent_job_run_deletion()")
    op.execute(
        "DROP FUNCTION public.purge_job_history_batch("
        "uuid, text, text, text, timestamptz, uuid[], integer, integer)"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_job_history_purge_batches_append_only "
        "ON public.job_history_purge_batches"
    )
    op.execute("DROP FUNCTION IF EXISTS public.prevent_job_history_purge_batch_mutation()")
    op.drop_table("job_history_purge_batches")
