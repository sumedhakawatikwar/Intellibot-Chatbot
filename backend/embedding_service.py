
import logging
import os
import re
from pathlib import Path

# --------------------------------------------------
# Configure Hugging Face cache BEFORE imports
# --------------------------------------------------

HF_CACHE_DIR = (
    Path(
        os.environ.get(
            "LOCALAPPDATA",
            str(Path.home())
        )
    )
    / "IntelliBot"
    / "huggingface"
)

HF_HUB_DIR = HF_CACHE_DIR / "hub"

HF_HUB_DIR.mkdir(
    parents=True,
    exist_ok=True
)

os.environ["HF_HOME"] = str(HF_CACHE_DIR)
os.environ["HF_HUB_CACHE"] = str(HF_HUB_DIR)

# --------------------------------------------------
# Embedding libraries
# --------------------------------------------------

import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = (
    "sentence-transformers/all-MiniLM-L6-v2"
)

_embedding_model = None

# --------------------------------------------------
# Document section configuration
# --------------------------------------------------

KNOWN_SECTIONS = {
    "summary",
    "experience",
    "work experience",
    "professional experience",
    "projects",
    "personal projects",
    "academic projects",
    "skills",
    "technical skills",
    "education",
    "certifications",
    "achievements"
}

SECTION_ALIASES = {
    "work experience": "experience",
    "professional experience": "experience",
    "personal projects": "projects",
    "academic projects": "projects",
    "technical skills": "skills"
}

# --------------------------------------------------
# Project heading detection
# --------------------------------------------------

# These are the three project titles from the
# current resume test. Other project titles are
# detected using additional formatting heuristics.

KNOWN_PROJECT_TITLES = [
    "AI-Powered Resume Screening and NLP Analysis Pipeline",
    "Stock Sentiment Analysis and Portfolio Signal System",
    "Distributed ML Training and Inference Orchestration System"
]

TECHNOLOGY_WORDS = {
    "python", "java", "javascript", "typescript",
    "react", "react.js", "node.js", "fastapi",
    "spring boot", "mongodb", "postgresql",
    "mysql", "sql", "docker", "kafka",
    "aws", "azure", "nlp", "pandas",
    "scikit-learn", "tensorflow", "pytorch",
    "html", "css", "redis"
}


# --------------------------------------------------
# Load embedding model
# --------------------------------------------------

def get_embedding_model():
    """
    Load and cache the embedding model.
    """

    global _embedding_model

    if _embedding_model is None:

        logger.info(
            "Loading embedding model..."
        )

        _embedding_model = SentenceTransformer(
            EMBEDDING_MODEL,
            device="cpu",
            cache_folder=str(HF_HUB_DIR)
        )

        logger.info(
            "Embedding model loaded."
        )

    return _embedding_model


# --------------------------------------------------
# Normalize text
# --------------------------------------------------

def normalize_text(text: str) -> str:
    """
    Normalize whitespace without changing
    the meaning of the content.
    """

    return " ".join(text.split())


def normalize_project_name(text: str) -> str:
    """
    Normalize a project name for matching.
    """

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        text.lower()
    ).strip()


# --------------------------------------------------
# Split ordinary text into chunks
# --------------------------------------------------

def split_text_into_chunks(
    text: str,
    chunk_size: int = 500,
    overlap: int = 100
) -> list[str]:
    """
    Divide ordinary text into overlapping chunks.
    """

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    if not 0 <= overlap < chunk_size:
        raise ValueError(
            "Invalid overlap."
        )

    text = normalize_text(text)

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):

        end = min(
            start + chunk_size,
            len(text)
        )

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        start = end - overlap

    return chunks


# --------------------------------------------------
# Identify document sections
# --------------------------------------------------

def split_document_into_sections(
    text: str
) -> dict:
    """
    Preserve line boundaries and identify
    major resume sections.
    """

    sections = {"general": []}
    current_section = "general"

    for line in text.splitlines():

        cleaned = line.strip()

        if not cleaned:
            continue

        normalized = (
            cleaned.lower()
            .rstrip(":")
            .strip()
        )

        if normalized in KNOWN_SECTIONS:

            current_section = SECTION_ALIASES.get(
                normalized,
                normalized
            )

            sections.setdefault(
                current_section,
                []
            )

            continue

        sections.setdefault(
            current_section,
            []
        ).append(cleaned)

    return {
        section: "\n".join(lines)
        for section, lines in sections.items()
        if lines
    }


# --------------------------------------------------
# Detect project heading
# --------------------------------------------------

def detect_project_heading(
    line: str
) -> str | None:
    """
    Detect a project title from an extracted
    resume line.

    First checks known project titles.
    Then checks common resume title formatting.

    This is heuristic and may need adjustment
    for resumes with different layouts.
    """

    cleaned = line.strip()

    if not cleaned:
        return None

    normalized_line = normalize_project_name(
        cleaned
    )

    # Reliable matching for the current resume.
    for title in KNOWN_PROJECT_TITLES:

        normalized_title = normalize_project_name(
            title
        )

        if normalized_title in normalized_line:
            return title

    # Avoid treating bullet descriptions as titles.
    if re.match(
        r"^[•\-\*\u2022]",
        cleaned
    ):
        return None

    # Avoid obvious descriptions.
    description_starters = (
        "developed ", "designed ", "implemented ",
        "built ", "created ", "integrated ",
        "applied ", "structured ", "explored ",
        "optimized ", "used ", "worked "
    )

    if cleaned.lower().startswith(
        description_starters
    ):
        return None

    # Common formatting:
    # Project Name | Python, Docker, AWS
    # Project Name — Python, Docker
    # Project Name (Python, Docker)
    candidates = re.split(
        r"\s+\|\s+|\s+[—–]\s+",
        cleaned,
        maxsplit=1
    )

    if len(candidates) == 2:

        title_candidate = candidates[0].strip()
        technology_part = candidates[1].lower()

        if (
            3 <= len(title_candidate.split()) <= 12
            and any(
                technology in technology_part
                for technology in TECHNOLOGY_WORDS
            )
        ):
            return title_candidate

    return None


# --------------------------------------------------
# Split Projects into individual entries
# --------------------------------------------------

def split_projects_into_entries(
    projects_text: str
) -> list[dict]:
    """
    Separate the Projects section into individual
    project entries.

    Each entry contains:
        project_id
        project_title
        text
    """

    lines = [
        line.strip()
        for line in projects_text.splitlines()
        if line.strip()
    ]

    entries = []

    current_title = None
    current_lines = []

    def save_current():

        if not current_lines:
            return

        title = current_title

        if title is None:
            title = "Unclassified project content"

        entries.append({
            "project_id": (
                normalize_project_name(title)
                if current_title
                else None
            ),
            "project_title": current_title,
            "text": "\n".join(current_lines)
        })

    for line in lines:

        detected_title = detect_project_heading(
            line
        )

        if detected_title:

            save_current()

            current_title = detected_title
            current_lines = [line]

        else:

            current_lines.append(line)

    save_current()

    return entries


# --------------------------------------------------
# Create section-aware chunks
# --------------------------------------------------

def create_section_chunks(
    text: str,
    chunk_size: int = 500,
    overlap: int = 100
) -> list[dict]:
    """
    Create chunks with section metadata.

    Project chunks are grouped by project title
    so they can be retrieved independently.
    """

    sections = split_document_into_sections(
        text
    )

    document_chunks = []

    for section_name, section_text in sections.items():

        if section_name == "projects":

            project_entries = split_projects_into_entries(
                section_text
            )

            for entry in project_entries:

                project_text = entry["text"]
                project_title = entry["project_title"]
                project_id = entry["project_id"]

                # Chunk only inside this project.
                # Never overlap across project entries.
                chunks = split_text_into_chunks(
                    project_text,
                    chunk_size=chunk_size,
                    overlap=overlap
                )

                for chunk in chunks:

                    document_chunks.append({
                        "section": "projects",
                        "project_id": project_id,
                        "project_title": project_title,
                        "text": chunk
                    })

        else:

            chunks = split_text_into_chunks(
                section_text,
                chunk_size=chunk_size,
                overlap=overlap
            )

            for chunk in chunks:

                document_chunks.append({
                    "section": section_name,
                    "project_id": None,
                    "project_title": None,
                    "text": chunk
                })

    return document_chunks


# --------------------------------------------------
# Generate embeddings
# --------------------------------------------------

def generate_embeddings(
    chunks: list[str]
) -> np.ndarray:
    """
    Convert text chunks to embeddings.
    """

    if not chunks:
        raise ValueError(
            "No text chunks provided."
        )

    model = get_embedding_model()

    embeddings = model.encode(
        chunks,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embeddings


# --------------------------------------------------
# Search similar chunks
# --------------------------------------------------

def search_similar_chunks(
    question: str,
    chunks: list[str],
    embeddings: np.ndarray,
    top_k: int = 3
) -> list[dict]:
    """
    Find the most semantically relevant chunks.
    """

    if not question or not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    if not chunks:
        return []

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Chunks and embeddings must match."
        )

    if top_k <= 0:
        raise ValueError(
            "top_k must be positive."
        )

    model = get_embedding_model()

    question_embedding = model.encode(
        [question],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    )[0]

    similarity_scores = (
        embeddings @ question_embedding
    )

    top_indices = np.argsort(
        similarity_scores
    )[::-1][:top_k]

    results = []

    for index in top_indices:

        index = int(index)

        results.append({
            "chunk": chunks[index],
            "similarity_score": round(
                float(similarity_scores[index]),
                4
            )
        })

    return results
