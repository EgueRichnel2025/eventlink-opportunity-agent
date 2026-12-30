"""Run the explicit, archive- and restore-verified Job History purge CLI."""

from opportunity_agent.maintenance.job_history_purge import main

if __name__ == "__main__":
    raise SystemExit(main())
