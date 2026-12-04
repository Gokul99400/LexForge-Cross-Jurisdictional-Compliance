from dataclasses import dataclass
from datetime import date

from app.models.legal_corpus import LegalProvision


@dataclass(frozen=True)
class CitationProposal:
    provision_id: str
    exact_quotation: str


@dataclass(frozen=True)
class CitationValidation:
    valid: bool
    notes: str | None = None


def validate_citations(
    proposals: list[CitationProposal],
    provisions_by_id: dict[str, LegalProvision],
    required_ids: set[str],
    applicable_date: date,
    jurisdictions: list[str],
    document_id: str | None,
    document_version: str | None,
) -> tuple[list[tuple[CitationProposal, LegalProvision]], CitationValidation]:
    """Deterministically require exact quote spans and verified effective corpus rows."""
    if not proposals:
        return [], CitationValidation(False, "No citations were supplied.")

    verified: list[tuple[CitationProposal, LegalProvision]] = []
    seen: set[str] = set()
    for proposal in proposals:
        provision = provisions_by_id.get(proposal.provision_id)
        if provision is None or proposal.provision_id not in required_ids:
            return [], CitationValidation(False, "A citation references evidence outside the retrieved set.")
        document = provision.document
        if provision.verification_status != "VERIFIED" or document.verification_status != "VERIFIED":
            return [], CitationValidation(False, "A cited provision is not verified.")
        if document.jurisdiction not in jurisdictions:
            return [], CitationValidation(False, "A citation does not match the selected jurisdiction.")
        if document_id is not None and str(document.id) != document_id:
            return [], CitationValidation(False, "A citation does not match the selected legal document.")
        if document_version is not None and document.version != document_version:
            return [], CitationValidation(False, "A citation does not match the selected document version.")
        if (
            document.effective_from is None
            or document.effective_from > applicable_date
            or (document.effective_to is not None and document.effective_to < applicable_date)
            or (provision.effective_from is not None and provision.effective_from > applicable_date)
            or (provision.effective_to is not None and provision.effective_to < applicable_date)
        ):
            return [], CitationValidation(False, "A cited provision is not effective on the selected date.")
        if not proposal.exact_quotation or proposal.exact_quotation not in provision.text:
            return [], CitationValidation(False, "A statutory quotation does not exactly match the stored text.")
        if proposal.provision_id not in seen:
            verified.append((proposal, provision))
            seen.add(proposal.provision_id)
    if seen != required_ids:
        return [], CitationValidation(False, "Citations and evidence attached to legal claims do not match.")
    return verified, CitationValidation(True)
