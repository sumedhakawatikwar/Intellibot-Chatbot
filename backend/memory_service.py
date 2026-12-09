
from backend.database_service import (
    initialize_database,
    create_conversation,
    save_message,
    load_messages,
    delete_conversation
)


# --------------------------------------------------
# Memory configuration
# --------------------------------------------------

MAX_HISTORY_MESSAGES = 10


# --------------------------------------------------
# Initialize SQLite
# --------------------------------------------------

initialize_database()


# --------------------------------------------------
# Get conversation history
# --------------------------------------------------

def get_conversation_history(
    conversation_id: str
) -> list[dict]:
    """
    Retrieve the latest conversation messages
    from SQLite in chronological order.

    The returned format remains compatible
    with ai_service.py and rag_service.py.
    """

    if not conversation_id:
        return []

    return load_messages(
        conversation_id=conversation_id,
        limit=MAX_HISTORY_MESSAGES
    )


# --------------------------------------------------
# Add message to conversation
# --------------------------------------------------

def add_message(
    conversation_id: str,
    role: str,
    content: str
) -> None:
    """
    Save a user or assistant message
    permanently in SQLite.
    """

    if not conversation_id:
        raise ValueError(
            "Conversation ID cannot be empty."
        )

    if role not in {"user", "assistant"}:
        raise ValueError(
            "Role must be 'user' or 'assistant'."
        )

    if not content or not content.strip():
        raise ValueError(
            "Message content cannot be empty."
        )

    save_message(
        conversation_id=conversation_id,
        role=role,
        content=content
    )


# --------------------------------------------------
# Clear conversation
# --------------------------------------------------

def clear_conversation(
    conversation_id: str
) -> None:
    """
    Delete a conversation and all its messages
    from SQLite.
    """

    if conversation_id:
        delete_conversation(
            conversation_id
        )
