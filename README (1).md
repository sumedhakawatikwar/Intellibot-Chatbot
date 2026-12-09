# IntelliBot — AI-Powered Chatbot and Document Assistant

IntelliBot is a web-based chatbot application built with **Python, FastAPI, and JavaScript**. It supports general conversations and question answering over uploaded PDF documents using a retrieval-augmented generation (RAG) workflow.

## Features

- **General chat:** Ask questions through a browser-based chat interface.
- **PDF document chat:** Upload a PDF and ask questions about its contents.
- **Conversation history:** Save and revisit conversations.
- **User authentication:** Registration and login functionality.
- **Notes:** Manage notes within the application.
- **Speech-related features:** Backend services for speech and transcription.
- **Additional integrations:** Services for weather and selected current-information requests.

Some features require local models, environment configuration, or external services to be available.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Local AI | Ollama (configured local model) |
| Document processing | PyMuPDF, sentence-transformers, NumPy |
| Storage | SQLite |

## Project Structure

```text
IntelliBot/
├── backend/             # API routes and application services
├── frontend/            # Browser interface
├── tests/               # Tests
├── data/                # Local runtime data (not committed)
├── main.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Getting Started (Windows / PowerShell)

### 1. Clone the repository

```powershell
git clone https://github.com/sumedhakawatikwar/Intellibot-Chatbot.git
cd Intellibot-Chatbot
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure local services

Install and start **Ollama**, and download the model configured in `backend/ai_service.py`. For example, if using `qwen3:4b`:

```powershell
ollama pull qwen3:4b
```

If you use features requiring credentials or configuration, create a local `.env` file with the environment variables expected by the backend. **Do not commit `.env` or real credentials.**

### 5. Run the application

```powershell
python -m uvicorn backend.app:app --reload
```

Open:

- **Web interface:** http://127.0.0.1:8000/ui
- **API documentation:** http://127.0.0.1:8000/docs

## Document Q&A Workflow

1. Upload a PDF through the application.
2. The backend extracts document text and prepares embeddings.
3. Relevant document passages are retrieved for a question.
4. The chatbot uses the retrieved context to produce an answer.

## Privacy and Repository Notes

The `.gitignore` excludes local environment files, virtual environments, databases, and uploaded document data. These files may contain private information and should not be committed. Do not publish real user accounts, chat histories, uploaded documents, or API credentials.

## Future Improvements

Potential extensions include more automated tests, deployment support, performance benchmarking, and expanded document formats.

## Project Information

**Project:** IntelliBot — AI-Powered Chatbot and Document Assistant  
**Program:** M.S. in Computer Science, Binghamton University
