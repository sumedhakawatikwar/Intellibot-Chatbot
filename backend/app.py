import logging
import uuid
from pathlib import Path

import fitz

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    UploadFile,
    File
)

from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from starlette.middleware.base import BaseHTTPMiddleware

from pydantic import BaseModel, Field

from backend.ai_service import (
    get_ai_response,
    explain_document_for_audio,
    create_study_notes_from_document
)

from backend.pdf_service import extract_text_from_pdf

from backend.speech_service import transcribe_wav

from backend.auth_service import (
    get_user_for_token,
    login_user,
    logout_token,
    register_user
)

from backend.email_service import (
    send_account_created_email,
    send_login_email
)

from backend.rag_service import (
    process_document,
    ask_document,
    list_saved_documents,
    get_document_preview
)

from backend.memory_service import (
    get_conversation_history,
    add_message,
    clear_conversation
)

from backend.database_service import (
    create_conversation,
    get_conversation,
    list_conversations,
    load_messages,
    rename_conversation,
    update_conversation_metadata,
    create_note,
    list_notes,
    get_note,
    update_note,
    delete_note
)


# --------------------------------------------------
# Configure logging
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Initialize FastAPI application
# --------------------------------------------------

app = FastAPI(
    title="IntelliBot API",
    description="AI-Powered Document & Knowledge Assistant",
    version="1.3.0"
)


# --------------------------------------------------
# Frontend configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


PUBLIC_PATHS = {
    "/",
    "/health",
    "/ui",
    "/auth/login",
    "/auth/register"
}


class LoginRequiredMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request, call_next):

        path = request.url.path

        if (
            request.method == "OPTIONS"
            or path in PUBLIC_PATHS
            or path.startswith("/static/")
        ):
            return await call_next(request)

        header = request.headers.get("authorization", "")
        token = ""

        if header.lower().startswith("bearer "):
            token = header[7:].strip()

        user = get_user_for_token(token)

        if user is None:

            return JSONResponse(
                status_code=401,
                content={"detail": "Please log in."}
            )

        request.state.user = user

        return await call_next(request)


app.add_middleware(LoginRequiredMiddleware)


# --------------------------------------------------
# Request models
# --------------------------------------------------

class ChatRequest(BaseModel):

    question: str = Field(min_length=1)

    conversation_id: str | None = None

    latitude: float | None = None

    longitude: float | None = None


class DocumentQuestionRequest(BaseModel):

    document_id: str

    question: str = Field(min_length=1)

    conversation_id: str | None = None


class NewChatRequest(BaseModel):

    chat_type: str = "general"

    document_id: str | None = None


class RenameChatRequest(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=100
    )


class NoteRequest(BaseModel):

    title: str = Field(min_length=1, max_length=120)

    content: str = Field(min_length=1, max_length=20000)

    source: str = "manual"

    document_id: str | None = None


class NoteUpdateRequest(BaseModel):

    title: str = Field(min_length=1, max_length=120)

    content: str = Field(min_length=1, max_length=20000)


class DocumentActionRequest(BaseModel):

    conversation_id: str | None = None


class AuthRequest(BaseModel):

    username: str = Field(min_length=1, max_length=254)

    password: str = Field(min_length=1, max_length=128)

    role: str = "student"


# --------------------------------------------------
# Home endpoint
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "Welcome to IntelliBot!",
        "status": "running"
    }


# --------------------------------------------------
# Health check endpoint
# --------------------------------------------------

@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


# --------------------------------------------------
# List saved PDF documents
# --------------------------------------------------

@app.get("/documents")
def get_saved_documents():

    try:

        documents = list_saved_documents()

        return {
            "total_documents": len(documents),
            "documents": documents
        }

    except Exception as e:

        logger.exception(
            "Failed to retrieve saved documents"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve saved documents."
        ) from e


# --------------------------------------------------
# Accounts
# --------------------------------------------------

def _bearer_token(request: Request) -> str:

    header = request.headers.get("authorization", "")

    if header.lower().startswith("bearer "):
        return header[7:].strip()

    return ""


@app.post("/auth/register")
def register(request: AuthRequest):

    try:

        account = register_user(
            request.username,
            request.password,
            request.role
        )

        account["email_sent"] = (
            send_account_created_email(
                account["username"]
            )
        )

        return account

    except ValueError as error:

        status = (
            409
            if "already registered" in str(error)
            else 400
        )

        raise HTTPException(
            status_code=status,
            detail=str(error)
        ) from error


@app.post("/auth/login")
def login(request: AuthRequest):

    try:

        session = login_user(
            request.username,
            request.password,
            request.role
        )

        session["email_sent"] = send_login_email(
            session["username"]
        )

        return session

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except PermissionError as error:

        raise HTTPException(
            status_code=401,
            detail=str(error)
        ) from error


@app.get("/auth/me")
def current_user(request: Request):

    user = getattr(request.state, "user", None)

    return {
        "username": user["username"],
        "role": user.get("role") or "student"
    }


@app.post("/auth/logout")
def logout(request: Request):

    logout_token(
        _bearer_token(request)
    )

    return {
        "message": "Logged out."
    }


# --------------------------------------------------
# Frontend chatbot interface
# --------------------------------------------------

@app.get("/ui")
def chatbot_ui():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


# --------------------------------------------------
# STEP 19.4 - LIST ALL SAVED CONVERSATIONS
# --------------------------------------------------

@app.get("/conversations")
def get_saved_conversations():
    """
    Return saved conversations ordered by
    their most recent activity.
    """

    try:

        conversations = list_conversations()

        return {
            "total_conversations": len(conversations),
            "conversations": conversations
        }

    except Exception as e:

        logger.exception(
            "Failed to list conversations"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve conversations."
        ) from e


# --------------------------------------------------
# Create a new conversation
# --------------------------------------------------

@app.post("/new-chat")
def new_chat(
    request: NewChatRequest | None = None
):
    """
    Create a unique conversation ID.

    Supports both old requests with no JSON body
    and new requests specifying chat type.
    """

    chat_type = (
        request.chat_type
        if request is not None
        else "general"
    )

    document_id = (
        request.document_id
        if request is not None
        else None
    )

    if chat_type not in {"general", "document"}:

        raise HTTPException(
            status_code=400,
            detail="Invalid chat type."
        )

    if chat_type == "document" and not document_id:

        raise HTTPException(
            status_code=400,
            detail="Document ID is required for Document Chat."
        )

    if chat_type == "document":

        documents = list_saved_documents()

        if not any(
            doc["document_id"] == document_id
            for doc in documents
        ):

            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

    conversation_id = str(
        uuid.uuid4()
    )

    create_conversation(
        conversation_id=conversation_id,
        chat_type=chat_type,
        document_id=document_id
    )

    return {
        "message": "New conversation created.",
        "conversation_id": conversation_id,
        "chat_type": chat_type,
        "document_id": document_id
    }


# --------------------------------------------------
# Get full conversation history
# --------------------------------------------------

@app.get("/conversation/{conversation_id}")
def get_chat_history(
    conversation_id: str
):
    """
    Retrieve all messages and metadata
    for a saved conversation.
    """

    conversation = get_conversation(
        conversation_id
    )

    if conversation is None:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    history = load_messages(
        conversation_id,
        limit=None
    )

    return {
        "conversation_id": conversation_id,
        "title": conversation["title"],
        "chat_type": conversation["chat_type"],
        "document_id": conversation["document_id"],
        "created_at": conversation["created_at"],
        "updated_at": conversation["updated_at"],
        "messages": history
    }


# --------------------------------------------------
# Rename a conversation
# --------------------------------------------------

@app.patch("/conversation/{conversation_id}/rename")
def rename_chat(
    conversation_id: str,
    request: RenameChatRequest
):
    """
    Rename a saved conversation.
    """

    try:

        renamed = rename_conversation(
            conversation_id,
            request.title
        )

        if not renamed:

            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "message": "Conversation renamed successfully.",
            "conversation_id": conversation_id,
            "title": request.title.strip()
        }

    except HTTPException:
        raise

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        ) from e


# --------------------------------------------------
# Delete conversation history
# --------------------------------------------------

@app.delete("/conversation/{conversation_id}")
def delete_chat_history(
    conversation_id: str
):
    """
    Delete a conversation and all its messages.
    """

    conversation = get_conversation(
        conversation_id
    )

    if conversation is None:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    clear_conversation(
        conversation_id
    )

    return {
        "message": "Conversation deleted successfully.",
        "conversation_id": conversation_id
    }


# --------------------------------------------------
# General AI chatbot endpoint with memory
# --------------------------------------------------

@app.post("/chat")
def chat(
    request: ChatRequest
):

    try:

        conversation_id = (
            request.conversation_id
            or str(uuid.uuid4())
        )

        existing_conversation = get_conversation(
            conversation_id
        )

        if existing_conversation is None:

            create_conversation(
                conversation_id,
                chat_type="general"
            )

        elif existing_conversation["chat_type"] == "document":

            raise HTTPException(
                status_code=400,
                detail="This conversation belongs to Document Chat."
            )

        # Retrieve previous conversation messages.
        history = get_conversation_history(
            conversation_id
        )

        # Generate AI response with memory.
        answer = get_ai_response(
            question=request.question,
            history=history,
            latitude=request.latitude,
            longitude=request.longitude
        )

        # Save the user message.
        add_message(
            conversation_id,
            "user",
            request.question.strip()
        )

        # Save the assistant response.
        add_message(
            conversation_id,
            "assistant",
            answer
        )

        return {
            "conversation_id": conversation_id,
            "question": request.question,
            "answer": answer
        }

    except HTTPException:
        raise

    except Exception as e:

        logger.exception(
            "IntelliBot AI request failed"
        )

        raise HTTPException(
            status_code=502,
            detail="AI service unavailable. Check server logs."
        ) from e


# --------------------------------------------------
# Microphone transcription
# --------------------------------------------------

@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...)
):

    audio = await file.read(
        4 * 1024 * 1024 + 1
    )

    if len(audio) > 4 * 1024 * 1024:

        raise HTTPException(
            status_code=413,
            detail="Recording is too long."
        )

    try:

        text = transcribe_wav(audio)

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Microphone transcription failed"
        )

        raise HTTPException(
            status_code=502,
            detail="Could not transcribe that recording."
        ) from error

    return {
        "text": text
    }


# --------------------------------------------------
# PDF upload and RAG indexing endpoint
# --------------------------------------------------

@app.post("/upload-pdf")
async def upload_pdf(
    file: UploadFile = File(...)
):

    max_file_size = 10 * 1024 * 1024

    if (
        not file.filename
        or not file.filename.lower().endswith(".pdf")
    ):

        raise HTTPException(
            status_code=400,
            detail="Please upload a valid PDF file."
        )

    try:

        pdf_bytes = await file.read(
            max_file_size + 1
        )

        if len(pdf_bytes) > max_file_size:

            raise HTTPException(
                status_code=413,
                detail="PDF is too large. Maximum size is 10 MB."
            )

        if not pdf_bytes.startswith(b"%PDF-"):

            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

        result = extract_text_from_pdf(
            pdf_bytes
        )

        if not result["text"].strip():

            raise HTTPException(
                status_code=400,
                detail="No readable text found in PDF."
            )

        document_id = str(
            uuid.uuid4()
        )

        rag_result = process_document(
            document_id,
            result["text"],
            filename=file.filename
        )

        return {
            "filename": file.filename,
            "message": "PDF uploaded and indexed successfully.",
            "document_id": document_id,
            "page_count": result["page_count"],
            "character_count": result["character_count"],
            "total_chunks": rag_result["total_chunks"],
            "text_preview": result["text"][:1000]
        }

    except HTTPException:
        raise

    except (fitz.FileDataError, ValueError) as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        ) from e

    except Exception as e:

        logger.exception(
            "PDF processing failed"
        )

        raise HTTPException(
            status_code=500,
            detail="PDF processing failed. Check server logs."
        ) from e

    finally:

        await file.close()


# --------------------------------------------------
# Document question answering with memory
# --------------------------------------------------

@app.post("/ask-document")
def ask_pdf_question(
    request: DocumentQuestionRequest
):

    try:

        conversation_id = (
            request.conversation_id
            or str(uuid.uuid4())
        )

        existing_conversation = get_conversation(
            conversation_id
        )

        if existing_conversation is None:

            create_conversation(
                conversation_id,
                chat_type="document",
                document_id=request.document_id
            )

        elif existing_conversation["chat_type"] == "document":

            if (
                existing_conversation["document_id"]
                and existing_conversation["document_id"]
                    != request.document_id
            ):

                raise HTTPException(
                    status_code=400,
                    detail="This conversation belongs to a different PDF."
                )

            update_conversation_metadata(
                conversation_id,
                chat_type="document",
                document_id=request.document_id
            )

        elif existing_conversation["chat_type"] == "general":

            # An unused conversation can be assigned
            # to Document Chat safely.
            existing_messages = load_messages(
                conversation_id,
                limit=1
            )

            if existing_messages:

                raise HTTPException(
                    status_code=400,
                    detail="This conversation already contains General Chat messages."
                )

            update_conversation_metadata(
                conversation_id,
                chat_type="document",
                document_id=request.document_id
            )

        # Preserve the existing RAG implementation.
        result = ask_document(
            document_id=request.document_id,
            question=request.question,
            conversation_id=conversation_id
        )

        return result

    except HTTPException:
        raise

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Document not found. Please upload the PDF again."
        )

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        ) from e

    except Exception as e:

        logger.exception(
            "Document question answering failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Could not answer the document question."
        ) from e


def _load_preview_or_404(document_id: str) -> dict:
    """
    Load saved PDF text or raise a client error.
    """

    try:

        preview = get_document_preview(document_id)

    except KeyError as error:

        raise HTTPException(
            status_code=404,
            detail="Document not found. Please upload the PDF again."
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    if not preview["text"].strip():

        raise HTTPException(
            status_code=400,
            detail="No readable text found in this PDF."
        )

    return preview


# --------------------------------------------------
# Spoken PDF explanation
# --------------------------------------------------

@app.post("/documents/{document_id}/explain")
def explain_pdf(
    document_id: str,
    request: DocumentActionRequest | None = None
):
    """
    Write a spoken-style explanation of a saved PDF.
    """

    preview = _load_preview_or_404(document_id)

    try:

        explanation = explain_document_for_audio(
            preview["filename"],
            preview["text"]
        )

    except Exception as error:

        logger.exception("PDF explanation failed")

        raise HTTPException(
            status_code=502,
            detail="AI service unavailable. Check server logs."
        ) from error

    conversation_id = _save_document_action(
        document_id,
        request.conversation_id if request else None,
        f"Explain this PDF out loud: {preview['filename']}",
        explanation
    )

    return {
        "document_id": document_id,
        "filename": preview["filename"],
        "conversation_id": conversation_id,
        "explanation": explanation
    }


# --------------------------------------------------
# Study notes generated from a PDF
# --------------------------------------------------

@app.post("/documents/{document_id}/study-notes")
def pdf_study_notes(
    document_id: str,
    request: DocumentActionRequest | None = None
):
    """
    Turn a saved PDF into study notes and store them.
    """

    preview = _load_preview_or_404(document_id)

    try:

        notes_text = create_study_notes_from_document(
            preview["filename"],
            preview["text"]
        )

        note = create_note(
            title=f"Notes: {preview['filename']}",
            content=notes_text,
            source="pdf",
            document_id=document_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception("Study notes failed")

        raise HTTPException(
            status_code=502,
            detail="AI service unavailable. Check server logs."
        ) from error

    conversation_id = _save_document_action(
        document_id,
        request.conversation_id if request else None,
        f"Make study notes from {preview['filename']}",
        notes_text
    )

    return {
        "document_id": document_id,
        "filename": preview["filename"],
        "conversation_id": conversation_id,
        "note": note
    }


def _save_document_action(
    document_id: str,
    conversation_id: str | None,
    user_text: str,
    assistant_text: str
) -> str | None:
    """
    Keep a PDF explanation or note inside the document chat.
    """

    if not conversation_id:
        return None

    existing = get_conversation(conversation_id)

    if existing is None:

        create_conversation(
            conversation_id,
            chat_type="document",
            document_id=document_id
        )

    elif existing["chat_type"] != "document":
        return None

    elif (
        existing["document_id"]
        and existing["document_id"] != document_id
    ):
        return None

    add_message(
        conversation_id,
        "user",
        user_text
    )

    add_message(
        conversation_id,
        "assistant",
        assistant_text
    )

    return conversation_id


# --------------------------------------------------
# Notes
# --------------------------------------------------

@app.get("/notes")
def get_notes():

    return {
        "notes": list_notes()
    }


@app.post("/notes")
def add_note(request: NoteRequest):

    try:

        note = create_note(
            title=request.title,
            content=request.content,
            source=request.source,
            document_id=request.document_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    return note


@app.patch("/notes/{note_id}")
def edit_note(
    note_id: int,
    request: NoteUpdateRequest
):

    try:

        note = update_note(
            note_id,
            request.title,
            request.content
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    if note is None:

        raise HTTPException(
            status_code=404,
            detail="Note not found."
        )

    return note


@app.delete("/notes/{note_id}")
def remove_note(note_id: int):

    if get_note(note_id) is None:

        raise HTTPException(
            status_code=404,
            detail="Note not found."
        )

    delete_note(note_id)

    return {
        "message": "Note deleted.",
        "id": note_id
    }