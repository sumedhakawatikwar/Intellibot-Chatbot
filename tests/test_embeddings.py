
from backend.embedding_service import (
    split_text_into_chunks,
    generate_embeddings,
    search_similar_chunks
)


def main():
    sample_text = """
    Artificial intelligence enables computers to perform
    tasks that normally require human intelligence.

    Machine learning is a branch of artificial intelligence.
    It allows computers to learn patterns from data.

    Natural language processing helps computers understand
    and generate human language.

    Computer vision enables machines to analyze images
    and videos.
    """

    chunks = split_text_into_chunks(
        sample_text,
        chunk_size=150,
        overlap=30
    )

    print("\nTotal chunks:", len(chunks))

    embeddings = generate_embeddings(chunks)

    print("Embeddings shape:", embeddings.shape)

    question = "How do computers learn from data?"

    results = search_similar_chunks(
        question,
        chunks,
        embeddings,
        top_k=2
    )

    print("\nQuestion:", question)
    print("\nMost relevant chunks:")

    for result in results:
        print("\nSimilarity:", result["similarity_score"])
        print("Text:", result["chunk"])


if __name__ == "__main__":
    main()
