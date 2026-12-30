"""Deployable FastAPI application for health checks and owner-only administration."""

from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.middleware.base import RequestResponseEndpoint

from opportunity_agent.bootstrap.access_tokens import install_access_token_verifier
from opportunity_agent.bootstrap.job_history import install_job_history_api
from opportunity_agent.bootstrap.official_opportunity_page_reviews import (
    install_official_opportunity_page_review_api,
)
from opportunity_agent.bootstrap.opportunity_catalog import install_opportunity_catalog_api
from opportunity_agent.bootstrap.source_governance import install_source_governance_api
from opportunity_agent.bootstrap.web_search import install_web_search_api
from opportunity_agent.configuration import (
    AccessTokenSettings,
    ObservabilitySettings,
    OfficialOpportunityReviewSettings,
    OpportunityCatalogServiceAuthSettings,
    SourceConnectorSettings,
    SourceGovernanceSettings,
    WebSearchSettings,
    WorkerRuntimeSettings,
)
from opportunity_agent.observability.metrics import (
    create_api_metrics,
    http_status_class,
    normalize_http_method,
    refresh_job_history_metrics,
    refresh_process_metrics,
    route_template,
)
from opportunity_agent.observability.tracing import (
    configure_tracing,
    instrument_fastapi_app,
    shutdown_tracing,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)


def create_app() -> FastAPI:
    """Create the API with fail-closed authentication and PostgreSQL governance storage.

    The database URL is mandatory. OIDC/JWKS and project-owner identity settings may
    remain unset during local development; in that case protected routes fail closed
    and health endpoints remain available for deployment diagnostics.
    """
    runtime_settings = WorkerRuntimeSettings()
    token_settings = AccessTokenSettings()
    tracing_provider = configure_tracing(
        service_name="opportunity-agent-api",
        settings=ObservabilitySettings(),
    )
    engine: AsyncEngine = create_postgres_async_engine(
        runtime_settings.require_database_url(),
        pool_settings=runtime_settings.create_pool_settings(),
    )
    oauth_ui = None
    if token_settings.is_oauth_ui_configured:
        oauth_ui = {
            "clientId": token_settings.client_id,
            "usePkceWithAuthorizationCodeGrant": True,
            "scopes": [
                "openid",
                "profile",
                "email",
                *token_settings.required_scopes,
            ],
        }
    app = FastAPI(
        title="EventLink Opportunity Agent API",
        version="0.1.0",
        swagger_ui_init_oauth=oauth_ui,
    )
    app.state.database_engine = engine
    app.state.tracer_provider = tracing_provider
    instrument_fastapi_app(app, tracing_provider)
    api_metrics = create_api_metrics()
    app.state.api_metrics = api_metrics
    admin_ui_directory = Path(__file__).parent / "static" / "match-resolution-cases"
    if admin_ui_directory.is_dir():
        app.mount(
            "/admin/match-resolution-cases",
            StaticFiles(directory=admin_ui_directory, html=True),
            name="match-resolution-cases-admin",
        )

    install_access_token_verifier(app, token_settings)
    session_factory = create_async_session_factory(engine)
    governance_settings = SourceGovernanceSettings()
    connector_settings = SourceConnectorSettings()
    catalog_service_auth_settings = OpportunityCatalogServiceAuthSettings()
    provider_settings = OfficialOpportunityReviewSettings()
    web_search_settings = WebSearchSettings()
    install_source_governance_api(
        app,
        session_factory=session_factory,
        settings=governance_settings,
    )
    install_job_history_api(
        app,
        session_factory=session_factory,
        settings=governance_settings,
    )
    install_opportunity_catalog_api(
        app,
        session_factory=session_factory,
        settings=connector_settings,
        service_auth_settings=catalog_service_auth_settings,
    )
    install_web_search_api(
        app,
        session_factory=session_factory,
        settings=web_search_settings,
    )
    install_official_opportunity_page_review_api(
        app,
        session_factory=session_factory,
        provider_settings=provider_settings,
        connector_settings=connector_settings,
        governance_settings=governance_settings,
    )
    app.router.on_shutdown.append(engine.dispose)
    app.router.on_shutdown.append(lambda: shutdown_tracing(tracing_provider))

    @app.middleware("http")
    async def observe_http_requests(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Record bounded HTTP metrics without exposing raw paths or request data."""
        method = normalize_http_method(request.method)
        started_at = perf_counter()
        status_code = 500
        api_metrics.requests_in_progress.labels(method=method).inc()
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            api_metrics.requests_in_progress.labels(method=method).dec()
            route = route_template(request.scope)
            api_metrics.requests_total.labels(
                method=method,
                route=route,
                status_class=http_status_class(status_code),
            ).inc()
            api_metrics.request_duration_seconds.labels(
                method=method,
                route=route,
            ).observe(perf_counter() - started_at)

    @app.get("/metrics", tags=["health"], include_in_schema=False)
    async def metrics() -> Response:
        """Expose HTTP and durable job aggregates to the internal Prometheus scraper."""
        await refresh_job_history_metrics(engine, api_metrics)
        await refresh_process_metrics(
            engine,
            api_metrics,
            max_overflow=runtime_settings.database_max_overflow,
        )
        return Response(
            content=generate_latest(api_metrics.registry),
            media_type=CONTENT_TYPE_LATEST,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/v1/auth/owner-console-config", tags=["authentication"])
    async def owner_console_auth_config(response: Response) -> dict[str, object]:
        """Expose only public OIDC client coordinates needed by the browser PKCE flow."""
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        enabled = token_settings.is_oauth_ui_configured
        return {
            "enabled": enabled,
            "authorization_url": token_settings.authorization_url if enabled else None,
            "token_url": token_settings.token_url if enabled else None,
            "client_id": token_settings.client_id if enabled else None,
            "scopes": (
                ["openid", "profile", "email", *token_settings.required_scopes] if enabled else []
            ),
        }

    @app.get("/health/live", tags=["health"])
    async def live() -> dict[str, str]:
        """Report that the API process and event loop are responding."""
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def ready() -> dict[str, str]:
        """Verify that the API can reach its PostgreSQL dependency."""
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except SQLAlchemyError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database is not ready.",
            ) from error
        return {"status": "ready"}

    return app


__all__ = ["create_app"]
