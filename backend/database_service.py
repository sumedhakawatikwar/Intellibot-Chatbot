import sqlite3
from pathlib import Path


# --------------------------------------------------
# Database configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

DATABASE_PATH = DATA_DIR / "intellibot.db"


# --------------------------------------------------
# Connect to SQLite
# --------------------------------------------------

def get_connection():
    """
    Create a SQLite database connection.
    """

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


# --------------------------------------------------
# Initialize and migrate database
# --------------------------------------------------

def initialize_database():
    """
    Create tables if they do not exist.

    Safely add new conversation metadata columns
    without deleting existing conversations or messages.
    """

    with get_connection() as connection:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(conversation_id)
                    ON DELETE CASCADE
            )
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
                idx_messages_conversation
            ON messages(conversation_id, id)
            """
        )

        # Find columns already present.
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(conversations)"
            ).fetchall()
        }

        # Add title column.
        if "title" not in existing_columns:

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN title TEXT
                """
            )

        # Add chat type column.
        if "chat_type" not in existing_columns:

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN chat_type TEXT NOT NULL
                    DEFAULT 'general'
                """
            )

        # Add document association.
        if "document_id" not in existing_columns:

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN document_id TEXT
                """
            )

        # Add last activity timestamp.
        if "updated_at" not in existing_columns:

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN updated_at TEXT
                """
            )

        # Give old conversations titles based on
        # their first user messages.
        connection.execute(
            """
            UPDATE conversations
            SET title = COALESCE(
                (
                    SELECT SUBSTR(
                        TRIM(m.content),
                        1,
                        80
                    )
                    FROM messages m
                    WHERE
                        m.conversation_id =
                            conversations.conversation_id
                        AND m.role = 'user'
                    ORDER BY m.id ASC
                    LIMIT 1
                ),
                'New Chat'
            )
            WHERE title IS NULL
               OR TRIM(title) = ''
            """
        )

        # Restore last activity for old conversations.
        connection.execute(
            """
            UPDATE conversations
            SET updated_at = COALESCE(
                (
                    SELECT MAX(m.created_at)
                    FROM messages m
                    WHERE
                        m.conversation_id =
                            conversations.conversation_id
                ),
                created_at
            )
            WHERE updated_at IS NULL
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
                idx_conversations_updated
            ON conversations(updated_at)
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual',
                document_id TEXT,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
            """
        )

        user_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            )
        }

        if "role" not in user_columns:
            connection.execute(
                """
                ALTER TABLE users
                ADD COLUMN role TEXT NOT NULL
                    DEFAULT 'student'
                """
            )

        connection.commit()


# --------------------------------------------------
# Create or register a conversation
# --------------------------------------------------

def create_conversation(
    conversation_id: str,
    chat_type: str = "general",
    document_id: str | None = None
):
    """
    Register a conversation in SQLite.

    Existing conversations will not be overwritten.
    """

    if chat_type not in {"general", "document"}:

        raise ValueError(
            "Chat type must be general or document."
        )

    if chat_type == "general":
        document_id = None

    initialize_database()

    with get_connection() as connection:

        connection.execute(
            """
            INSERT OR IGNORE INTO conversations (
                conversation_id,
                title,
                chat_type,
                document_id,
                updated_at
            )
            VALUES (
                ?,
                'New Chat',
                ?,
                ?,
                CURRENT_TIMESTAMP
            )
            """,
            (
                conversation_id,
                chat_type,
                document_id
            )
        )

        connection.commit()


# --------------------------------------------------
# Update conversation metadata
# --------------------------------------------------

def update_conversation_metadata(
    conversation_id: str,
    chat_type: str,
    document_id: str | None = None
) -> bool:
    """
    Update a conversation's chat type and document.

    This will be used by the FastAPI endpoints.
    """

    if chat_type not in {"general", "document"}:

        raise ValueError(
            "Invalid chat type."
        )

    if chat_type == "general":
        document_id = None

    initialize_database()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            UPDATE conversations
            SET chat_type = ?,
                document_id = ?
            WHERE conversation_id = ?
            """,
            (
                chat_type,
                document_id,
                conversation_id
            )
        )

        connection.commit()

        return cursor.rowcount > 0


# --------------------------------------------------
# Save a message
# --------------------------------------------------

def save_message(
    conversation_id: str,
    role: str,
    content: str
):
    """
    Save one user or assistant message.

    Automatically use the first user message
    as the conversation title.
    """

    if role not in {"user", "assistant"}:

        raise ValueError(
            "Invalid message role."
        )

    if not isinstance(content, str) or not content.strip():

        raise ValueError(
            "Message content cannot be empty."
        )

    initialize_database()

    clean_content = content.strip()

    with get_connection() as connection:

        # Ensure conversation exists.
        connection.execute(
            """
            INSERT OR IGNORE INTO conversations (
                conversation_id,
                title,
                chat_type,
                updated_at
            )
            VALUES (
                ?,
                'New Chat',
                'general',
                CURRENT_TIMESTAMP
            )
            """,
            (conversation_id,)
        )

        # Count previous user messages.
        previous_user_count = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM messages
            WHERE conversation_id = ?
              AND role = 'user'
            """,
            (conversation_id,)
        ).fetchone()["total"]

        # Save the message.
        connection.execute(
            """
            INSERT INTO messages (
                conversation_id,
                role,
                content
            )
            VALUES (?, ?, ?)
            """,
            (
                conversation_id,
                role,
                clean_content
            )
        )

        # Automatically title the conversation
        # using its first user message.
        if (
            role == "user"
            and previous_user_count == 0
        ):

            automatic_title = clean_content[:80]

            connection.execute(
                """
                UPDATE conversations
                SET title = ?
                WHERE conversation_id = ?
                  AND (
                      title IS NULL
                      OR title = 'New Chat'
                  )
                """,
                (
                    automatic_title,
                    conversation_id
                )
            )

        # Record recent activity.
        connection.execute(
            """
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = ?
            """,
            (conversation_id,)
        )

        connection.commit()


# --------------------------------------------------
# Retrieve conversation messages
# --------------------------------------------------

def load_messages(
    conversation_id: str,
    limit: int | None = 10
) -> list[dict]:
    """
    Load messages in chronological order.

    limit=10:
        Load the latest 10 messages for AI memory.

    limit=None:
        Load the entire conversation for the sidebar.
    """

    initialize_database()

    with get_connection() as connection:

        if limit is None:

            rows = connection.execute(
                """
                SELECT role, content
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id ASC
                """,
                (conversation_id,)
            ).fetchall()

        else:

            if limit <= 0:
                return []

            rows = connection.execute(
                """
                SELECT role, content
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    conversation_id,
                    limit
                )
            ).fetchall()

            rows = list(reversed(rows))

    return [
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in rows
    ]


# --------------------------------------------------
# Get a single conversation
# --------------------------------------------------

def get_conversation(
    conversation_id: str
) -> dict | None:
    """
    Retrieve one conversation's metadata.
    """

    initialize_database()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT
                conversation_id,
                title,
                chat_type,
                document_id,
                created_at,
                updated_at
            FROM conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,)
        ).fetchone()

    return dict(row) if row else None


# --------------------------------------------------
# Rename a conversation
# --------------------------------------------------

def rename_conversation(
    conversation_id: str,
    new_title: str
) -> bool:
    """
    Rename an existing conversation.
    """

    if not isinstance(new_title, str):

        raise ValueError(
            "Conversation title must be text."
        )

    clean_title = new_title.strip()

    if not clean_title:

        raise ValueError(
            "Conversation title cannot be empty."
        )

    if len(clean_title) > 100:

        raise ValueError(
            "Conversation title must be 100 characters or less."
        )

    initialize_database()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            UPDATE conversations
            SET title = ?
            WHERE conversation_id = ?
            """,
            (
                clean_title,
                conversation_id
            )
        )

        connection.commit()

        return cursor.rowcount > 0


# --------------------------------------------------
# Delete a conversation
# --------------------------------------------------

def delete_conversation(
    conversation_id: str
):
    """
    Delete a conversation and its associated messages.

    SQLite foreign-key cascading removes the messages.
    """

    initialize_database()

    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,)
        )

        connection.commit()


# --------------------------------------------------
# List saved conversations
# --------------------------------------------------

def list_conversations() -> list[dict]:
    """
    List conversations with titles, types,
    document IDs, dates, and message counts.

    Most recently active chats appear first.
    """

    initialize_database()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                c.conversation_id,
                c.title,
                c.chat_type,
                c.document_id,
                c.created_at,
                c.updated_at,
                COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN messages m
                ON c.conversation_id = m.conversation_id
            GROUP BY c.conversation_id
            ORDER BY
                c.updated_at DESC,
                c.created_at DESC,
                c.conversation_id DESC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


# --------------------------------------------------
# Study notes
# --------------------------------------------------

def create_note(
    title: str,
    content: str,
    source: str = "manual",
    document_id: str | None = None
) -> dict:
    """
    Save a note the user can reopen later.
    """

    clean_title = (title or "").strip()
    clean_content = (content or "").strip()
    clean_source = (source or "manual").strip() or "manual"

    if not clean_title:
        raise ValueError("Note title cannot be empty.")

    if not clean_content:
        raise ValueError("Note content cannot be empty.")

    if len(clean_title) > 120:
        clean_title = clean_title[:120].rstrip()

    if len(clean_content) > 20000:
        raise ValueError(
            "Note is too long. Maximum size is 20,000 characters."
        )

    if clean_source not in {"manual", "chat", "pdf"}:
        raise ValueError("Invalid note source.")

    initialize_database()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO notes (
                title,
                content,
                source,
                document_id
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                clean_title,
                clean_content,
                clean_source,
                document_id
            )
        )

        connection.commit()

        note_id = cursor.lastrowid

    note = get_note(note_id)

    if note is None:
        raise RuntimeError("Note was saved but could not be read back.")

    return note


def list_notes() -> list[dict]:
    """
    Return notes with the newest update first.
    """

    initialize_database()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                id,
                title,
                content,
                source,
                document_id,
                created_at,
                updated_at
            FROM notes
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_note(note_id: int) -> dict | None:
    """
    Return one saved note.
    """

    initialize_database()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT
                id,
                title,
                content,
                source,
                document_id,
                created_at,
                updated_at
            FROM notes
            WHERE id = ?
            """,
            (note_id,)
        ).fetchone()

    return dict(row) if row else None


def update_note(
    note_id: int,
    title: str,
    content: str
) -> dict | None:
    """
    Update the title and body of a note.
    """

    clean_title = (title or "").strip()
    clean_content = (content or "").strip()

    if not clean_title:
        raise ValueError("Note title cannot be empty.")

    if not clean_content:
        raise ValueError("Note content cannot be empty.")

    if len(clean_title) > 120:
        clean_title = clean_title[:120].rstrip()

    if len(clean_content) > 20000:
        raise ValueError(
            "Note is too long. Maximum size is 20,000 characters."
        )

    initialize_database()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            UPDATE notes
            SET
                title = ?,
                content = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                clean_title,
                clean_content,
                note_id
            )
        )

        connection.commit()

        if cursor.rowcount == 0:
            return None

    return get_note(note_id)


def delete_note(note_id: int) -> bool:
    """
    Delete one note.
    """

    initialize_database()

    with get_connection() as connection:

        cursor = connection.execute(
            """
            DELETE FROM notes
            WHERE id = ?
            """,
            (note_id,)
        )

        connection.commit()

        return cursor.rowcount > 0


# --------------------------------------------------
# Initialize database when imported
# --------------------------------------------------

initialize_database()