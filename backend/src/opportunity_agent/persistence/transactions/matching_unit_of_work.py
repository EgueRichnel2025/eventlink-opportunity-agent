"""SQLAlchemy implementation of the matching transaction boundary."""

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.ports.repositories.matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    MatchResolutionEvidenceChangeRepository,
    OpportunityMatchDecisionRepository,
    OpportunityMatchEvaluationRepository,
    OpportunityMatchResolutionCaseRepository,
)
from opportunity_agent.persistence.repositories.matching import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyMatchResolutionEvidenceChangeRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
    SqlAlchemyOpportunityMatchEvaluationRepository,
    SqlAlchemyOpportunityMatchResolutionCaseRepository,
)


class SqlAlchemyMatchingUnitOfWork:
    """One short-lived AsyncSession shared by matching repositories."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._match_decisions: OpportunityMatchDecisionRepository | None = None
        self._cannot_link_constraints: CannotLinkConstraintRepository | None = None
        self._match_candidates: MatchCandidateRepository | None = None
        self._match_resolution_evidence_changes: MatchResolutionEvidenceChangeRepository | None = (
            None
        )
        self._match_evaluations: OpportunityMatchEvaluationRepository | None = None
        self._match_resolution_cases: OpportunityMatchResolutionCaseRepository | None = None
        self._committed = False

    @property
    def match_decisions(self) -> OpportunityMatchDecisionRepository:
        if self._match_decisions is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._match_decisions

    @property
    def cannot_link_constraints(self) -> CannotLinkConstraintRepository:
        if self._cannot_link_constraints is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._cannot_link_constraints

    @property
    def match_resolution_evidence_changes(self) -> MatchResolutionEvidenceChangeRepository:
        if self._match_resolution_evidence_changes is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._match_resolution_evidence_changes

    @property
    def match_candidates(self) -> MatchCandidateRepository:
        if self._match_candidates is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._match_candidates

    @property
    def match_evaluations(self) -> OpportunityMatchEvaluationRepository:
        if self._match_evaluations is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._match_evaluations

    @property
    def match_resolution_cases(self) -> OpportunityMatchResolutionCaseRepository:
        if self._match_resolution_cases is None:
            raise RuntimeError("Matching unit of work has not been entered.")
        return self._match_resolution_cases

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("Matching unit of work cannot be entered twice.")
        session = self._session_factory()
        try:
            await session.begin()
        except BaseException:
            await session.close()
            raise
        self._session = session
        self._match_decisions = SqlAlchemyOpportunityMatchDecisionRepository(session)
        self._cannot_link_constraints = SqlAlchemyCannotLinkConstraintRepository(session)
        self._match_candidates = SqlAlchemyMatchCandidateRepository(session)
        self._match_resolution_evidence_changes = SqlAlchemyMatchResolutionEvidenceChangeRepository(
            session
        )
        self._match_evaluations = SqlAlchemyOpportunityMatchEvaluationRepository(session)
        self._match_resolution_cases = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        session = self._session
        if session is None:
            return
        try:
            if exc_type is not None or not self._committed:
                await session.rollback()
        finally:
            await session.close()
            self._session = None
            self._match_decisions = None
            self._cannot_link_constraints = None
            self._match_candidates = None
            self._match_resolution_evidence_changes = None
            self._match_evaluations = None
            self._match_resolution_cases = None
            self._committed = False

    async def commit(self) -> None:
        session = self._session
        if session is None:
            raise RuntimeError("Matching unit of work must be entered before commit.")
        if self._committed:
            raise RuntimeError("Matching unit of work has already been committed.")
        await session.commit()
        self._committed = True
