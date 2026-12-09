
import fitz  # PyMuPDF


def extract_text_from_pdf(pdf_bytes: bytes) -> dict:
    """
    Extract readable text from an uploaded PDF.
    """

    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
        page_count = len(document)
        extracted_pages = []

        for page in document:
            text = page.get_text("text")
            extracted_pages.append(text)

    full_text = "\n".join(extracted_pages).strip()

    return {
        "page_count": page_count,
        "character_count": len(full_text),
        "text": full_text
    }
