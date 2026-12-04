from pydantic import BaseModel, Field

from app.services.citation_validator import CitationProposal


INSUFFICIENT_EVIDENCE = (
    "I could not find sufficient verified legal evidence in the current LexForge corpus to answer this question reliably."
)


class GroundedClaim(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    evidence_ids: list[str] = Field(min_length=1, max_length=10)


class ProposedCitation(BaseModel):
    provision_id: str
    exact_quotation: str


class GeneratedLegalAnswer(BaseModel):
    direct_answer: GroundedClaim
    relevant_provisions: list[GroundedClaim] = Field(default_factory=list, max_length=10)
    applicability: GroundedClaim
    comparison: GroundedClaim | None = None
    technical_implications: list[GroundedClaim] = Field(default_factory=list, max_length=10)
    assumptions: list[str] = Field(default_factory=list, max_length=10)
    missing_facts: list[str] = Field(default_factory=list, max_length=10)
    follow_up_questions: list[str] = Field(default_factory=list, max_length=10)
    citations: list[ProposedCitation] = Field(default_factory=list, max_length=15)


def referenced_evidence(answer: GeneratedLegalAnswer) -> set[str]:
    claims = [answer.direct_answer, answer.applicability, *answer.relevant_provisions, *answer.technical_implications]
    if answer.comparison:
        claims.append(answer.comparison)
    return {evidence_id for claim in claims for evidence_id in claim.evidence_ids}


def citation_proposals(answer: GeneratedLegalAnswer) -> list[CitationProposal]:
    return [CitationProposal(provision_id=item.provision_id, exact_quotation=item.exact_quotation) for item in answer.citations]


def answer_requires_review(answer: GeneratedLegalAnswer, retrieved_ids: set[str]) -> bool:
    return not referenced_evidence(answer).issubset(retrieved_ids)
