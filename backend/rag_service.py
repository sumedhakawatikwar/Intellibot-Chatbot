import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from backend.embedding_service import (
    create_section_chunks,
    generate_embeddings,
    search_similar_chunks,
    normalize_project_name,
)

from backend.ai_service import get_document_answer

from backend.memory_service import (
    get_conversation_history,
    add_message,
)


# ==================================================
# STEP 18.8 - PERSISTENT DOCUMENT MANAGEMENT
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DOCUMENT_STORAGE_DIR = BASE_DIR / "data" / "documents"

DOCUMENT_STORAGE_DIR.mkdir(
    parents=True,
    exist_ok=True
)

document_store = {}

active_project_store = {}

document_store_lock = threading.RLock()


# ==================================================
# DOCUMENT ID VALIDATION
# ==================================================

def validate_document_id(document_id: str) -> str:

    if not isinstance(document_id, str):
        raise ValueError("Invalid document ID.")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}",
        document_id
    ):
        raise ValueError(
            "Document ID contains invalid characters."
        )

    return document_id


# ==================================================
# DOCUMENT STORAGE PATHS
# ==================================================

def get_document_paths(document_id: str) -> tuple:

    document_id = validate_document_id(document_id)

    document_dir = DOCUMENT_STORAGE_DIR / document_id

    metadata_path = document_dir / "metadata.json"

    embeddings_path = document_dir / "embeddings.npy"

    return (
        document_dir,
        metadata_path,
        embeddings_path
    )


# ==================================================
# ATOMIC JSON STORAGE
# ==================================================

def save_json_atomic(
    destination: Path,
    data: dict
) -> None:

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=".metadata_",
            suffix=".tmp",
            delete=False
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                data,
                temporary_file,
                ensure_ascii=False,
                indent=2
            )

        os.replace(
            temporary_path,
            destination
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink()


# ==================================================
# ATOMIC EMBEDDING STORAGE
# ==================================================

def save_embeddings_atomic(
    destination: Path,
    embeddings
) -> None:

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=".embeddings_",
            suffix=".tmp",
            delete=False
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            np.save(
                temporary_file,
                np.asarray(
                    embeddings,
                    dtype=np.float32
                ),
                allow_pickle=False
            )

        os.replace(
            temporary_path,
            destination
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink()


# ==================================================
# SAVE DOCUMENT TO DISK
# ==================================================

def save_document_to_disk(
    document_id: str,
    document: dict
) -> None:

    (
        document_dir,
        metadata_path,
        embeddings_path
    ) = get_document_paths(document_id)

    document_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    metadata = {
        "storage_version": 1,
        "document_id": document_id,
        "filename": document.get("filename"),
        "uploaded_at": document.get("uploaded_at"),
        "chunks": document["chunks"],
        "project_catalog": document["project_catalog"]
    }

    # Save embeddings first.
    save_embeddings_atomic(
        embeddings_path,
        document["embeddings"]
    )

    # Metadata is written last.
    save_json_atomic(
        metadata_path,
        metadata
    )


# ==================================================
# LOAD DOCUMENT FROM DISK
# ==================================================

def load_document_from_disk(
    document_id: str
) -> dict:

    (
        document_dir,
        metadata_path,
        embeddings_path
    ) = get_document_paths(document_id)

    if (
        not metadata_path.is_file()
        or not embeddings_path.is_file()
    ):
        raise KeyError(
            "Document not found. Please upload it again."
        )

    try:

        with metadata_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

        if (
            metadata.get("storage_version") != 1
            or metadata.get("document_id") != document_id
        ):
            raise ValueError(
                "Unsupported or invalid document metadata."
            )

        chunks = metadata["chunks"]

        project_catalog = metadata["project_catalog"]

        embeddings = np.load(
            embeddings_path,
            allow_pickle=False
        )

        if (
            not isinstance(chunks, list)
            or not isinstance(project_catalog, list)
            or embeddings.ndim != 2
            or len(chunks) != len(embeddings)
        ):
            raise ValueError(
                "Stored document data is inconsistent."
            )

        return {
            "chunks": chunks,
            "embeddings": embeddings,
            "project_catalog": project_catalog,
            "filename": metadata.get("filename"),
            "uploaded_at": metadata.get("uploaded_at")
        }

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError
    ) as error:

        raise ValueError(
            "Saved document could not be loaded. "
            "Please upload the PDF again."
        ) from error


# ==================================================
# GET DOCUMENT FROM CACHE OR DISK
# ==================================================

def get_document(document_id: str) -> dict:

    document_id = validate_document_id(document_id)

    with document_store_lock:

        if document_id in document_store:
            return document_store[document_id]

        document = load_document_from_disk(
            document_id
        )

        document_store[document_id] = document

        return document


def get_document_preview(
    document_id: str,
    max_chars: int = 12000
) -> dict:
    """
    Return the filename and a text sample
    large enough for a spoken explanation
    or a set of study notes.
    """

    document = get_document(document_id)

    pieces = []
    size = 0

    for chunk in document["chunks"]:

        text = (
            chunk.get("text", "")
            if isinstance(chunk, dict)
            else str(chunk)
        ).strip()

        if not text:
            continue

        remaining = max_chars - size

        if remaining <= 0:
            break

        pieces.append(text[:remaining])
        size += min(len(text), remaining)

    return {
        "filename": document.get("filename") or "document",
        "text": "\n\n".join(pieces)
    }


# ==================================================
# STEP 18.8 - LIST ALL SAVED DOCUMENTS
# ==================================================

def list_saved_documents() -> list[dict]:

    documents = []

    for document_dir in DOCUMENT_STORAGE_DIR.iterdir():

        if not document_dir.is_dir():
            continue

        document_id = document_dir.name

        try:

            validate_document_id(document_id)

            (
                _,
                metadata_path,
                embeddings_path
            ) = get_document_paths(document_id)

            if (
                not metadata_path.is_file()
                or not embeddings_path.is_file()
            ):
                continue

            with metadata_path.open(
                "r",
                encoding="utf-8"
            ) as file:

                metadata = json.load(file)

            if (
                metadata.get("storage_version") != 1
                or metadata.get("document_id") != document_id
                or not isinstance(
                    metadata.get("chunks"),
                    list
                )
            ):
                continue

            filename = metadata.get("filename")

            if not filename:
                filename = (
                    "Previously uploaded PDF "
                    f"({document_id[:8]})"
                )

            documents.append({
                "document_id": document_id,
                "filename": filename,
                "uploaded_at": metadata.get(
                    "uploaded_at"
                ),
                "total_chunks": len(
                    metadata["chunks"]
                ),
                "total_projects": len(
                    metadata.get(
                        "project_catalog",
                        []
                    )
                )
            })

        except (
            OSError,
            ValueError,
            TypeError,
            KeyError
        ):
            continue

    documents.sort(
        key=lambda item: item["uploaded_at"] or "",
        reverse=True
    )

    return documents


# ==================================================
# SECTION KEYWORDS
# ==================================================

SECTION_KEYWORDS = {
    "projects": [
        "project",
        "projects",
        "built",
        "developed projects"
    ],
    "experience": [
        "experience",
        "internship",
        "internships",
        "worked",
        "companies",
        "employment"
    ],
    "skills": [
        "skills",
        "technologies",
        "programming languages",
        "tech stack"
    ],
    "education": [
        "education",
        "degree",
        "university",
        "college",
        "graduation"
    ]
}


# ==================================================
# DETECT QUESTION SECTION
# ==================================================

def detect_question_section(
    question: str
) -> str | None:

    question_lower = question.lower()

    for section, keywords in SECTION_KEYWORDS.items():

        for keyword in keywords:

            if re.search(
                rf"\b{re.escape(keyword)}\b",
                question_lower
            ):
                return section

    return None


# ==================================================
# DETECT FOLLOW-UP QUESTIONS
# ==================================================

def is_follow_up_question(
    question: str
) -> bool:

    patterns = [
        r"\bthat\b",
        r"\bthis\b",
        r"\bit\b",
        r"\bthose\b",
        r"\bthem\b",
        r"\bmore about\b",
        r"\bin simple words\b",
        r"\bin detail\b",
        r"\bexplain further\b"
    ]

    return any(
        re.search(
            pattern,
            question.lower()
        )
        for pattern in patterns
    )


# ==================================================
# DETECT BROAD SECTION QUESTIONS
# ==================================================

def is_broad_section_question(
    question: str,
    section: str | None
) -> bool:

    if not section:
        return False

    patterns = {
        "projects": [
            r"\ball (?:my |the )?projects\b",
            r"\bmy projects\b",
            r"\blist (?:my |the )?projects\b",
            r"\bwhat projects\b",
            r"\bwhich projects\b",
            r"\bprojects have i\b"
        ],
        "experience": [
            r"\bmy (?:work )?experience\b",
            r"\ball (?:my |the )?internships\b",
            r"\blist (?:my |the )?internships\b"
        ],
        "skills": [
            r"\bmy (?:technical )?skills\b",
            r"\ball (?:my |the )?skills\b",
            r"\blist (?:my |the )?skills\b"
        ],
        "education": [
            r"\bmy education\b",
            r"\bmy degrees\b",
            r"\beducational background\b"
        ]
    }

    return any(
        re.search(
            pattern,
            question.lower()
        )
        for pattern in patterns.get(
            section,
            []
        )
    )


# ==================================================
# BUILD PROJECT CATALOG
# ==================================================

def build_project_catalog(
    document_chunks: list[dict]
) -> list[dict]:

    catalog = []
    seen = set()

    for chunk in document_chunks:

        project_id = chunk.get("project_id")
        project_title = chunk.get("project_title")

        if not project_id or not project_title:
            continue

        if project_id in seen:
            continue

        seen.add(project_id)

        catalog.append({
            "project_id": project_id,
            "project_title": project_title
        })

    return catalog


# ==================================================
# FIND EXPLICIT PROJECT
# ==================================================

def find_explicit_project(
    question: str,
    project_catalog: list[dict]
) -> str | None:

    normalized_question = normalize_project_name(
        question
    )

    # First try full-title matching.
    for project in project_catalog:

        title = project["project_title"]

        normalized_title = normalize_project_name(
            title
        )

        if (
            normalized_title
            and normalized_title in normalized_question
        ):
            return project["project_id"]

    # Then try partial-title matching.
    question_words = set(
        normalized_question.split()
    )

    stop_words = {
        "and", "the", "system", "project",
        "analysis", "pipeline", "my",
        "about", "tell", "me", "explain",
        "that", "this"
    }

    matches = []

    for project in project_catalog:

        title_words = set(
            normalize_project_name(
                project["project_title"]
            ).split()
        ) - stop_words

        overlap = len(
            title_words & question_words
        )

        if overlap >= 2:
            matches.append((
                overlap,
                project["project_id"]
            ))

    if not matches:
        return None

    matches.sort(reverse=True)

    if (
        len(matches) == 1
        or matches[0][0] > matches[1][0]
    ):
        return matches[0][1]

    return None


# ==================================================
# FIND PROJECT IN CONVERSATION HISTORY
# ==================================================

def find_project_in_history(
    history: list[dict],
    project_catalog: list[dict]
) -> str | None:

    for message in reversed(history):

        if message.get("role") != "user":
            continue

        project_id = find_explicit_project(
            message.get("content", ""),
            project_catalog
        )

        if project_id:
            return project_id

    return None


# ==================================================
# GET PREVIOUS QUESTION SECTION
# ==================================================

def get_previous_section(
    history: list[dict]
) -> str | None:

    for message in reversed(history):

        if message.get("role") != "user":
            continue

        section = detect_question_section(
            message.get("content", "")
        )

        if section:
            return section

    return None


# ==================================================
# SAVE CONVERSATION TO SQLITE
# ==================================================

def save_conversation(
    conversation_id: str | None,
    question: str,
    answer: str
) -> None:

    if not conversation_id:
        return

    add_message(
        conversation_id,
        "user",
        question.strip()
    )

    add_message(
        conversation_id,
        "assistant",
        answer
    )


# ==================================================
# PROCESS UPLOADED PDF
# ==================================================

def process_document(
    document_id: str,
    text: str,
    filename: str | None = None
) -> dict:

    document_id = validate_document_id(document_id)

    document_chunks = create_section_chunks(
        text,
        chunk_size=500,
        overlap=100
    )

    if not document_chunks:
        raise ValueError(
            "No readable text found in the document."
        )

    embeddings = generate_embeddings([
        chunk["text"]
        for chunk in document_chunks
    ])

    embeddings = np.asarray(
        embeddings,
        dtype=np.float32
    )

    if (
        embeddings.ndim != 2
        or len(embeddings) != len(document_chunks)
    ):
        raise ValueError(
            "Embedding generation returned "
            "an unexpected shape."
        )

    project_catalog = build_project_catalog(
        document_chunks
    )

    document = {
        "chunks": document_chunks,
        "embeddings": embeddings,
        "project_catalog": project_catalog,
        "filename": (
            Path(filename.replace("\\", "/")).name
            if filename else None
        ),
        "uploaded_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    # Persist document before caching.
    save_document_to_disk(
        document_id,
        document
    )

    with document_store_lock:
        document_store[document_id] = document

    return {
        "document_id": document_id,
        "total_chunks": len(document_chunks),
        "total_projects": len(project_catalog)
    }


# ==================================================
# RETRIEVE RELEVANT DOCUMENT CHUNKS
# ==================================================

def retrieve_document_chunks(
    question: str,
    document: dict,
    target_section: str | None,
    project_id: str | None,
    broad_question: bool
) -> list[dict]:

    chunks = document["chunks"]
    embeddings = document["embeddings"]

    selected_indices = list(
        range(len(chunks))
    )

    # Filter by section.
    if target_section:

        section_indices = [
            i
            for i, chunk in enumerate(chunks)
            if chunk["section"] == target_section
        ]

        if section_indices:
            selected_indices = section_indices

    # Filter by selected project.
    if project_id:

        project_indices = [
            i
            for i in selected_indices
            if chunks[i].get("project_id") == project_id
        ]

        if not project_indices:
            return []

        selected_indices = project_indices

    if not selected_indices:
        return []

    # Return all chunks belonging to a specific project.
    if project_id:

        return [
            {
                "chunk": chunks[i]["text"],
                "section": chunks[i]["section"],
                "project_id": chunks[i].get(
                    "project_id"
                ),
                "project_title": chunks[i].get(
                    "project_title"
                ),
                "similarity_score": None
            }
            for i in selected_indices
        ]

    # Broad section question.
    if (
        target_section
        and broad_question
        and len(selected_indices) <= 20
    ):

        return [
            {
                "chunk": chunks[i]["text"],
                "section": chunks[i]["section"],
                "project_id": chunks[i].get(
                    "project_id"
                ),
                "project_title": chunks[i].get(
                    "project_title"
                ),
                "similarity_score": None
            }
            for i in selected_indices
        ]

    selected_texts = [
        chunks[i]["text"]
        for i in selected_indices
    ]

    selected_embeddings = embeddings[
        selected_indices
    ]

    results = search_similar_chunks(
        question=question,
        chunks=selected_texts,
        embeddings=selected_embeddings,
        top_k=min(
            3,
            len(selected_texts)
        )
    )

    enriched_results = []
    used_indices = set()

    for result in results:

        matched_index = None

        for i in selected_indices:

            if i in used_indices:
                continue

            if (
                chunks[i]["text"]
                == result["chunk"]
            ):
                matched_index = i
                used_indices.add(i)
                break

        if matched_index is None:
            continue

        enriched_results.append({
            "chunk": result["chunk"],
            "section": chunks[
                matched_index
            ]["section"],
            "project_id": chunks[
                matched_index
            ].get("project_id"),
            "project_title": chunks[
                matched_index
            ].get("project_title"),
            "similarity_score": result[
                "similarity_score"
            ]
        })

    return enriched_results


# ==================================================
# ASK QUESTIONS ABOUT A PDF
# ==================================================

def ask_document(
    document_id: str,
    question: str,
    conversation_id: str | None = None
) -> dict:

    if not question or not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    # Load saved document.
    document = get_document(document_id)

    # Load SQLite conversation history.
    history = (
        get_conversation_history(
            conversation_id
        )
        if conversation_id
        else []
    )

    project_catalog = document[
        "project_catalog"
    ]

    # ----------------------------------------------
    # Identify question section
    # ----------------------------------------------

    target_section = detect_question_section(
        question
    )

    broad_question = is_broad_section_question(
        question,
        target_section
    )

    explicit_project = find_explicit_project(
        question,
        project_catalog
    )

    state_key = (
        document_id,
        conversation_id
    )

    project_id = explicit_project

    # ----------------------------------------------
    # Resolve project follow-up
    # ----------------------------------------------

    if (
        not project_id
        and is_follow_up_question(question)
        and conversation_id
    ):

        project_id = active_project_store.get(
            state_key
        )

        if not project_id:

            project_id = find_project_in_history(
                history,
                project_catalog
            )

    # Broad questions must include all projects.
    if broad_question:
        project_id = None

    # ----------------------------------------------
    # Resolve section for follow-up
    # ----------------------------------------------

    if project_id:

        target_section = "projects"

    elif (
        not target_section
        and is_follow_up_question(question)
    ):

        target_section = get_previous_section(
            history
        )

    # ----------------------------------------------
    # Clarify ambiguous project references
    # ----------------------------------------------

    if (
        not project_id
        and not broad_question
        and is_follow_up_question(question)
        and target_section == "projects"
        and len(project_catalog) > 1
    ):

        titles = "\n".join(
            f"- {project['project_title']}"
            for project in project_catalog
        )

        answer = (
            "Which project would you like me "
            "to explain?\n\n"
            f"{titles}"
        )

        save_conversation(
            conversation_id,
            question,
            answer
        )

        return {
            "document_id": document_id,
            "conversation_id": conversation_id,
            "question": question,
            "detected_section": "projects",
            "selected_project": None,
            "answer": answer,
            "sources": []
        }

    # ----------------------------------------------
    # Maintain active project state
    # ----------------------------------------------

    if conversation_id:

        if broad_question:

            active_project_store.pop(
                state_key,
                None
            )

        elif explicit_project:

            active_project_store[
                state_key
            ] = explicit_project

        elif project_id:

            active_project_store[
                state_key
            ] = project_id

    # ----------------------------------------------
    # Retrieve PDF context
    # ----------------------------------------------

    retrieval_question = question

    if (
        is_follow_up_question(question)
        and not project_id
    ):

        previous_questions = [
            message.get("content", "")
            for message in history
            if message.get("role") == "user"
        ]

        if previous_questions:

            retrieval_question = (
                f"{previous_questions[-1]}\n"
                f"{question}"
            )

    results = retrieve_document_chunks(
        question=retrieval_question,
        document=document,
        target_section=target_section,
        project_id=project_id,
        broad_question=broad_question
    )

    context = "\n\n".join(
        item["chunk"]
        for item in results
    )

    # ----------------------------------------------
    # Prepare AI model input
    # ----------------------------------------------

    answer_history = history
    answer_question = question

    if project_id:

        # Prevent other project discussions
        # from affecting this project's answer.
        answer_history = []

        selected_title = next(
            (
                item["project_title"]
                for item in project_catalog
                if item["project_id"] == project_id
            ),
            None
        )

        if selected_title:

            answer_question = (
                f"Regarding the project "
                f"'{selected_title}': {question}"
            )

    # ----------------------------------------------
    # Generate document-grounded answer
    # ----------------------------------------------

    answer = get_document_answer(
        question=answer_question,
        context=context,
        history=answer_history
    )

    # ----------------------------------------------
    # Save conversation to SQLite
    # ----------------------------------------------

    save_conversation(
        conversation_id,
        question,
        answer
    )

    selected_project = next(
        (
            item["project_title"]
            for item in project_catalog
            if item["project_id"] == project_id
        ),
        None
    )

    return {
        "document_id": document_id,
        "conversation_id": conversation_id,
        "question": question,
        "detected_section": target_section,
        "broad_question": broad_question,
        "selected_project": selected_project,
        "answer": answer,
        "sources": results
    }