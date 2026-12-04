import json
import logging

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.config import Settings
from app.services.response_validator import GeneratedLegalAnswer
from app.services.retrieval_service import RetrievedEvidence

logger = logging.getLogger(__name__)


SYSTEM_INSTRUCTION = """You are LexForge's evidence-grounded legal assistant.
Use ONLY the supplied verified legal provisions for legal claims. The prior conversation is context only, never legal evidence.
Do not use general model knowledge to fill gaps. Never invent statutory citations, quotations, dates, or document versions.
Keep statutory text separate from interpretation, state assumptions and missing facts, and distinguish possible tension from a direct conflict.
Every legal claim must list one or more supplied provision IDs that directly support it. For each cited ID, provide an exact, verbatim substring from that provision.
Assumptions may describe only facts about the user's scenario, never legal rules.
If the evidence does not establish a point, say it is uncertain or missing; do not make a legal claim about it.
Recommend human legal review for uncertain interpretations. Do not include real patient identifiers or sensitive health information.
Return only JSON matching this shape:
{
  "direct_answer": {"text": "...", "evidence_ids": ["..."]},
  "relevant_provisions": [{"text": "...", "evidence_ids": ["..."]}],
  "applicability": {"text": "...", "evidence_ids": ["..."]},
  "comparison": {"text": "...", "evidence_ids": ["..."]} or null,
  "technical_implications": [{"text": "...", "evidence_ids": ["..."]}],
  "assumptions": ["..."],
  "missing_facts": ["..."],
  "follow_up_questions": ["..."],
  "citations": [{"provision_id": "...", "exact_quotation": "verbatim substring"}]
}"""


class ChatGenerationError(RuntimeError):
    pass


def generate_legal_answer(
    *,
    query: str,
    evidence: list[RetrievedEvidence],
    recent_context: list[dict[str, str]],
    settings: Settings,
) -> GeneratedLegalAnswer:
    if not settings.GEMINI_API_KEY:
        raise ChatGenerationError("The legal assistant's Gemini service is not configured.")

    evidence_context = [
        {
            "provision_id": str(item.provision.id),
            "jurisdiction": item.provision.document.jurisdiction,
            "document": item.provision.document.title,
            "version": item.provision.document.version,
            "reference": item.provision.reference,
            "effective_from": (
                eff.isoformat()
                if (eff := (item.provision.effective_from or item.provision.document.effective_from))
                else None
            ),
            "exact_stored_text": item.provision.text,
        }
        for item in evidence
    ]
    prompt = json.dumps(
        {
            "current_question": query,
            "conversation_context_only_not_evidence": recent_context,
            "retrieved_verified_evidence": evidence_context,
        },
        ensure_ascii=True,
        default=str,
    )
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        if not response.text:
            raise ChatGenerationError("Gemini returned an empty response.")
        payload = json.loads(response.text)
        return GeneratedLegalAnswer.model_validate(payload)
    except ChatGenerationError:
        raise
    except (ValidationError, json.JSONDecodeError) as exc:
        logger.warning("Gemini returned invalid structured output; error_type=%s", type(exc).__name__)
        raise ChatGenerationError("The legal assistant returned an invalid structured response.") from exc
    except Exception as exc:
        logger.error("Gemini generate_content failed; error_type=%s", type(exc).__name__)
        raise ChatGenerationError("The legal assistant's Gemini service is temporarily unavailable.") from exc
