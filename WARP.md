# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Project Overview

OmniAI is an AI-powered automation workspace that combines conversational intelligence, workflow automation, and data insights. The system uses a multi-agent architecture where Gemini LLM acts as the central reasoning core, with specialized agents handling specific automation tasks (chat, SQL queries, email, reports, voice).

## Core Architecture

### Multi-Agent Orchestration

The system uses **LangGraph** for intelligent routing between specialized agents:

1. **Router Layer** (`orchestrator/router.py`):
   - Uses Gemini to detect user intent from natural language
   - Classifies intents: `chat`, `sql`, `email`, `report`, `voice`, `download`
   - Extracts parameters (email addresses, query questions, etc.) using LLM-based parsing
   - Falls back to regex-based detection if LLM fails
   - Routes requests to appropriate agent based on detected intent

2. **Agent Layer**:
   - **Chat Agent** (`agents/chat_agent.py`): General conversation using Gemini API with context retention
   - **SQL Agent** (`agents/sql_agent.py`): Converts natural language to SQL using Vanna.ai, executes queries, generates Plotly visualizations
   - **Email Agent**: Drafts, modifies, and sends emails (referenced in router but file not present)
   - **Report Agent**: Generates PDF reports with charts (referenced but not implemented)
   - **Voice Agent**: Speech-to-text and text-to-speech (referenced but not implemented)

3. **Graph Layer** (`orchestrator/graph.py`): LangGraph workflow definitions (file referenced but not present)

### Key Design Patterns

- **Lazy Initialization**: Vanna database connection/training happens at Flask app startup to avoid repeated initialization
- **LLM-First Intent Detection**: Uses Gemini to parse user intent before falling back to regex patterns
- **Embedded Visualizations**: Plotly charts are converted to HTML divs and embedded directly in responses
- **Logging-First Development**: Every important step includes logging for debugging (`logger.info/error`)

## Environment Configuration

Required environment variables (stored in `.env`):

```
GEMINI_API_KEY=<your-key>           # Google Gemini API key
GEMINI_MODEL=gemini-2.0-flash       # Gemini model version
MYSQL_HOST=localhost                # MySQL database host
MYSQL_DBNAME=ingres_db              # Database name (groundwater data)
MYSQL_USER=root                     # Database user
MYSQL_PASSWORD=<password>           # Database password
MYSQL_PORT=3306                     # Database port
VANNA_API_KEY=<your-key>            # Vanna.ai API key for text-to-SQL
ELEVENLABS_API_KEY=<your-key>       # ElevenLabs API for STT/TTS
PORT=5000                           # Flask server port
```

## Common Development Commands

### Running the Application

```powershell
# Install dependencies
pip install -r requirements.txt

# Run Flask development server
python app.py

# Server runs on http://localhost:5000 with auto-reload enabled
```

### Database Operations

```powershell
# Test database connection
python utils/db_connection.py

# Initialize and test SQL agent (connects to DB, trains Vanna)
python agents/sql_agent.py
```

### Testing Individual Components

```powershell
# Test chat agent
python agents/chat_agent.py

# Test SQL agent with sample query
python agents/sql_agent.py
```

**Note**: No formal test framework is currently configured. Tests are run by executing agent files directly with their `if __name__ == "__main__"` blocks.

## Critical Implementation Details

### SQL Agent & Vanna.ai

- **Custom Vanna Class**: Combines `VannaDB_VectorStore` and `GoogleGeminiChat` to use Gemini for SQL generation
- **Training**: Automatically trains on database schema and DDL at startup
- **Visualization Pipeline**:
  1. Generate Plotly code using `vn.generate_plotly_code()`
  2. Create figure with `vn.get_plotly_figure()`
  3. Convert to HTML with `fig.to_html(include_plotlyjs=False, full_html=False)`
  4. Return embedded HTML div for frontend rendering
- **Global State**: Uses `_vanna_initialized` flag to prevent re-initialization
- **Error Handling**: Continues operation even if training fails (uses pre-trained model)

### Flask Application Structure

- **Single Route App**: Main routes are `/` (UI), `/chat` (text), `/stt` (speech-to-text)
- **TTS Generation**: Only generated when `enable_tts: true` in request to save resources
- **Werkzeug Reloader**: Vanna initialization skips in parent process (`WERKZEUG_RUN_MAIN` check)
- **ElevenLabs Integration**:
  - STT uses `scribe_v1` model
  - TTS uses `eleven_multilingual_v2` model with voice ID `JBFqnCBsd6RMkjVDRZzb`
  - Audio saved to `static/audio/response.mp3`

### Intent Detection

The router uses a two-stage approach:

1. **LLM-Based** (Primary): Sends classification prompt to Gemini with examples, expects JSON response with `{intent, parameters}`
2. **Regex-Based** (Fallback): Matches keywords if LLM fails:
   - SQL: `show|get|find|list|total|count|average|district|state|year|recharge|extraction|groundwater|annual|table|database|query`
   - Report: `report|pdf|generate report`
   - Email: `email|draft|send|mail`
   - Default: `chat`

### Database Schema

The MySQL database (`ingres_db`) contains groundwater data for India:

- **states**: `state_id`, `state_name`
- **districts**: `district_id`, `district_name`, `state_id`
- **groundwater_data**: Detailed yearly metrics including:
  - Recharge data (monsoon/non-monsoon, rainfall/other sources)
  - Annual totals and natural discharges
  - Extraction by category (irrigation, industrial, domestic)
  - Future allocations and stage of extraction

## Development Guidelines

### Code Style

- Use comprehensive logging at every significant step (info, warning, error levels)
- Include docstrings with Args/Returns sections for all functions
- Handle exceptions gracefully with fallback behavior where appropriate
- Prefer descriptive variable names matching the domain (e.g., `intent`, `parameters`, `question`)

### Adding New Agents

1. Create agent file in `agents/` directory
2. Implement main function with signature: `def agent_node(input_data: dict) -> dict`
3. Return standardized response: `{'status': 'success'/'error', 'text': str, ...additional fields}`
4. Import in `orchestrator/router.py`
5. Add intent detection logic (LLM examples + regex fallback)
6. Add routing case in `route_message()` function

### Extending Intent Detection

When adding new intents:
- Add examples to the LLM classification prompt in `detect_intent_with_gemini()`
- Add regex pattern to `fallback_regex_intent()` for robustness
- Define parameter extraction logic in the prompt

### Working with Visualizations

- Always use Vanna's built-in `generate_plotly_code()` and `get_plotly_figure()` for consistency
- Set `include_plotlyjs=False` to avoid duplicate library loads
- Use `full_html=False` to get embeddable div only
- Include unique div IDs using timestamps to support multiple charts
- Update layout with explicit dimensions: `fig.update_layout(height=500, autosize=True)`

## Project-Specific Conventions

- **State Management**: Currently stateless; future state should be added to router's `input_data['state']` parameter
- **Context Handling**: Chat context passed as list of `{role, content}` objects
- **Error Responses**: Always include `'status': 'error'` and `'error': <message>` keys
- **Model Selection**: Uses `gemini-2.0-flash` for fast responses; consider `gemini-2.0-flash-lite` for SQL generation
- **Voice Features**: Integrated but audio handling primarily on frontend side

## Troubleshooting

### Vanna Initialization Issues
- Check `VANNA_API_KEY` and `GEMINI_API_KEY` in `.env`
- Verify MySQL connection credentials
- Look for "No email" error → training failed but queries may still work
- Check logs for "Vanna already initialized" to confirm single initialization

### Intent Detection Failures
- Enable debug logging to see raw LLM responses
- Check for markdown code blocks in response (auto-stripped but may indicate formatting issues)
- Verify regex fallback is catching expected patterns

### Visualization Not Displaying
- Confirm `chart_html` is in response with `logger.info(response.keys())`
- Check that Plotly.js is loaded in frontend HTML
- Verify `include_plotlyjs=False` and `full_html=False` settings
- Look for unique div IDs in generated HTML

## Windows-Specific Notes

This project is developed on Windows (PowerShell). When working with paths:
- Use raw strings or double backslashes for Windows paths
- Flask runs on `0.0.0.0:5000` by default
- Virtual environment activation: `.\venv\Scripts\Activate.ps1`
