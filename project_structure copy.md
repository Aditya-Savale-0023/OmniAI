# OmniAI Project Structure

This document outlines the file structure of the OmniAI project to serve as context for IDEs or AI assistants.

## Root Directory (`/`)
- `main.py` — The entry point of the FastAPI application. Sets up routers, databases, scheduling, and static file serving.
- `database.py` — SQLAlchemy async database configuration (`get_db`, base metadata, engine setup).
- `config.py` — Pydantic BaseSettings for the app (API keys, DB credentials, SMTP, ChromaDB path, etc.).
- `requirements.txt` — Python dependencies (FastAPI, SQLAlchemy, Vanna, Plotly, etc.).
- `.env` and `.env.example` — Environment variable configuration.
- `omniai.db` — SQLite database for the application's internal state (conversations, drafts, pins, schedules).
- Various `*.md` files — Documentation and implementation plans (`README.md`, `QUICKSTART.md`, `PHASE4_IMPLEMENTATION_PLAN.md`, etc.).

## `/core` (Core Utilities)
- `llm.py` — Initializes the Gemini AI model instance using `google.generativeai`.
- `exceptions.py` — Custom exception classes for API error handling.
- `dependencies.py` — FastAPI dependencies (if any).

## `/models` (SQLAlchemy Database Models)
Contains SQLAlchemy ORM models for the app's internal database (`omniai.db`).
- `conversation.py` — `Conversation` (chat threads) and `Message` (chat history) models.
- `draft.py` — `EmailDraft` model for the email composition system.
- `schedule.py` — `ScheduledReport` model for APScheduler background cron jobs.
- `document.py` — `Document` model tracking uploaded files (PDFs, PPTXs) and their vector embeddings.
- `pin.py` — `Pin` model representing saved charts/reports on the dashboard.
- `dashboard_board.py` — `DashboardBoard` model for creating multiple named dashboard tabs.

## `/schemas` (Pydantic Validation Models)
Contains Pydantic schemas for request/response validation in API routers.
- `chat.py` — Schemas for chat endpoint (`ChatRequest`, `ChatResponse`).
- `document.py` — Schemas for document upload, pins, and boards (`DocumentResponse`, `PinCreateRequest`, `BoardCreateRequest`, etc.).
- `email.py` — Schemas for email drafting (`DraftCreateRequest`, `DraftUpdateRequest`).
- `report.py` — Schemas for scheduled/generated reports.
- `schedule.py` — Schemas for schedule CRUD operations.

## `/routers` (FastAPI API Endpoints)
The REST API endpoints that the frontend calls.
- `chat.py` — `/api/chat` (Main intent-routing endpoint).
- `dashboard.py` — `/api/dashboard` (CRUD for dashboard boards and pinned charts).
- `documents.py` — `/api/documents` (File upload and processing).
- `email.py` — `/api/drafts` (Email draft management and sending).
- `report.py` — `/api/report` (Report generation and downloading).
- `schedules.py` — `/api/schedules` (CRUD for scheduled cron jobs).
- `voice.py` — `/api/voice` (Text-to-speech interaction via ElevenLabs).

## `/services` (Business Logic)
This is where the heavy lifting happens. The routers call these services.
- `intent_service.py` — Uses LLM to classify user messages into intents (`sql`, `email`, `schedule`, `knowledge`, `report`, `clear`, `chat`).
- `chat_service.py` — General conversational AI handling.
- `sql_service.py` — Connects to MSSQL/MySQL using **Vanna AI** for txt2sql translation. Executes queries, trains schema, splits compound questions using Gemini, and generates Plotly charts.
- `email_service.py` — Manages email drafting, updating, attachments, and SMTP transmission.
- `rag_service.py` — Handles processing of uploaded documents (PDF/PPTX), chunking, generating embeddings, and storing them in ChromaDB.
- `scheduler_service.py` — Sets up `APScheduler` cron jobs to run `_execute_scheduled_report` routinely, parsing natural language schedules via Gemini.
- `report_service.py` — Generates PDF reports using `reportlab`, combining DataFrames, Plotly chart images, and AI summaries.
- `summarizer_service.py` — Generates brief text summaries from query result sets.
- `voice_service.py` — Generates TTS audio via ElevenLabs API.

## `/templates` (Frontend HTML)
Vanilla HTML, CSS (Tailwind via CDN), and JS templates rendered by Jinja2.
- `base.html` — The master layout, includes sidebar, Tailwind config, and API wrapper functions.
- `index.html` — Landing page.
- `chat.html` — Main conversational UI with message history, typing indicators, and chart rendering.
- `dashboard.html` — Drag-and-drop sortable dashboard for pinned charts grouped by boards.
- `documents.html` — Document upload interface for the knowledge base.
- `drafts.html` — Email draft composition and management UI.
- `schedules.html` — UI for managing scheduled automated reports.

## Runtime Directories
- `/chroma_db` — Local vector database storing Vanna schema training and Document embeddings.
- `/uploads` — Directory where user-uploaded files are temporarily stored.
- `/reports` and `/reports/charts` — Storage for generated PDF reports and intermediate PNG chart snapshots.
