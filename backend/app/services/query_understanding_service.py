from dataclasses import dataclass
import re


TOPIC_TERMS: dict[str, tuple[str, ...]] = {
    "health data": ("health", "medical", "patient", "diagnosis", "clinical"),
    "international transfers": ("transfer", "cross-border", "international", "export", "germany"),
    "security safeguards": ("security", "safeguard", "encryption", "access", "technical"),
    "data processing": ("processing", "process", "consent", "purpose", "controller"),
    "data subject rights": ("right", "access", "erasure", "correction", "data principal"),
}


@dataclass(frozen=True)
class UnderstoodQuery:
    retrieval_query: str
    keyword_query: str
    topics: list[str]
    inferred_jurisdictions: list[str]
    data_categories: list[str]
    purpose: str | None


def understand_query(query: str, recent_user_messages: list[str]) -> UnderstoodQuery:
    """Resolve short follow-ups from user turns only; assistant text is never legal evidence."""
    normalized = query.strip()
    terms = [term for term, indicators in TOPIC_TERMS.items() if any(item in normalized.lower() for item in indicators)]
    keyword_query = normalized
    if len(normalized.split()) < 7 and recent_user_messages:
        keyword_query = f"{recent_user_messages[-1]} {normalized}"
    retrieval_query = keyword_query
    if len(normalized.split()) < 7 and recent_user_messages:
        terms = sorted(set(terms + [
            term for term, indicators in TOPIC_TERMS.items()
            if any(item in keyword_query.lower() for item in indicators)
        ]))
    if terms:
        retrieval_query = f"{keyword_query} {' '.join(terms)}"
    lowered = retrieval_query.lower()
    jurisdictions = []
    if re.search(r"\b(?:india|indian)\b", lowered):
        jurisdictions.append("India")
    if re.search(r"\b(?:eu|european union|europe|germany|german)\b", lowered):
        jurisdictions.append("European Union")
    data_categories = []
    if any(term in lowered for term in ("personal data", "patient", "health", "medical")):
        data_categories.append("Personal data")
    if any(term in lowered for term in ("patient", "health", "medical", "diagnosis", "clinical")):
        data_categories.append("Health data")
    purpose = (
        "International healthcare consultation"
        if any(term in lowered for term in ("doctor", "patient", "medical", "healthcare", "consultation"))
        else None
    )
    return UnderstoodQuery(
        retrieval_query=retrieval_query,
        keyword_query=keyword_query,
        topics=terms,
        inferred_jurisdictions=jurisdictions,
        data_categories=data_categories,
        purpose=purpose,
    )
