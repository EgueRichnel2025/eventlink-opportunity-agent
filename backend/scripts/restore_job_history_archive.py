"""Entry point for the explicit, additive Job History archive restore command."""

from opportunity_agent.maintenance.job_history_restore import main

if __name__ == "__main__":
    raise SystemExit(main())
