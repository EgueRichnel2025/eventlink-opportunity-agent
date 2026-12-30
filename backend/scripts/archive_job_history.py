"""Entry point for the copy-only Job History archive command."""

from opportunity_agent.maintenance.job_history_archive import main

if __name__ == "__main__":
    raise SystemExit(main())
