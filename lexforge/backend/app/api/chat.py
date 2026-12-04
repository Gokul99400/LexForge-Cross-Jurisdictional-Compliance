from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.dependencies import verify_csrf_if_cookie_auth, verify_origin
from app.core.permissions import Permission, require_permission
from app.core.rate_limit import rate_limiter
from app.database.session import get_db
from app.models.chat import ChatConversation, ChatMessage
from app.models.legal_corpus import LegalDocument
from app.models.user import User
from app.schemas.chat import (
    ChatConversationResponse,
    ChatConversationSummaryResponse,
    ChatMessageRequest,
    ChatMessageResponse,
    CorpusOptionResponse,
    ConversationCreateRequest,
)
from app.services.chat_service import SensitiveInputError, process_user_message
from app.services.retrieval_service import RetrievalProviderError
from app.agents.chat_agent import ChatGenerationError

router = APIRouter(
    prefix="/api/chat",
    tags=["AI Legal Assistant"],
    dependencies=[Depends(verify_origin), Depends(verify_csrf_if_cookie_auth)],
)


def _owned_conversation(db: Session, conversation_id: UUID, user_id: UUID) -> ChatConversation:
    conversation = db.scalar(
        select(ChatConversation).where(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == user_id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return conversation


@router.post("/conversations", response_model=ChatConversationSummaryResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
    settings: Settings = Depends(get_settings),
) -> ChatConversation:
    rate_limiter.check(
        f"chat:{current_user.id}",
        settings.CHAT_RATE_LIMIT_MAX_REQUESTS,
        settings.CHAT_RATE_LIMIT_WINDOW_SECONDS,
    )
    conversation = ChatConversation(
        user_id=current_user.id,
        jurisdictions=payload.jurisdictions,
        regulatory_category=payload.regulatory_category,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/conversations", response_model=list[ChatConversationSummaryResponse])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> list[ChatConversation]:
    return list(
        db.scalars(
            select(ChatConversation)
            .where(ChatConversation.user_id == current_user.id)
            .order_by(ChatConversation.updated_at.desc())
        ).all()
    )


@router.get("/corpus", response_model=list[CorpusOptionResponse])
def list_verified_corpus_options(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> list[LegalDocument]:
    return list(
        db.scalars(
            select(LegalDocument)
            .where(LegalDocument.verification_status == "VERIFIED")
            .order_by(LegalDocument.jurisdiction, LegalDocument.title, LegalDocument.version)
        ).all()
    )


@router.get("/conversations/{conversation_id}", response_model=ChatConversationResponse)
def get_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> ChatConversation:
    return _owned_conversation(db, conversation_id, current_user.id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_200_OK)
def delete_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> dict[str, str]:
    conversation = _owned_conversation(db, conversation_id, current_user.id)
    db.delete(conversation)
    db.commit()
    return {"message": "Conversation deleted."}


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    conversation_id: UUID,
    payload: ChatMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
    settings: Settings = Depends(get_settings),
) -> ChatMessage:
    rate_limiter.check(
        f"chat:{current_user.id}",
        settings.CHAT_RATE_LIMIT_MAX_REQUESTS,
        settings.CHAT_RATE_LIMIT_WINDOW_SECONDS,
    )
    conversation = _owned_conversation(db, conversation_id, current_user.id)
    try:
        return process_user_message(
            db,
            conversation,
            user_id=current_user.id,
            content=payload.content,
            jurisdictions=payload.jurisdictions,
            document_id=payload.document_id,
            legal_date=payload.legal_date,
            document_version=payload.document_version,
            regulatory_category=payload.regulatory_category,
            settings=settings,
        )
    except SensitiveInputError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except RetrievalProviderError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ChatGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/conversations/{conversation_id}/messages", response_model=list[ChatMessageResponse])
def list_messages(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> list[ChatMessage]:
    _owned_conversation(db, conversation_id, current_user.id)
    return list(
        db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.conversation_id == conversation_id,
                ChatMessage.user_id == current_user.id,
            )
            .order_by(ChatMessage.created_at.asc())
        ).all()
    )
