# Git Upload Guide for OmniAI Project

## Files to Upload to Git

### Core Application Files
```
app.py                          # Main Flask application
requirements.txt                # Python dependencies (if exists)
.gitignore                      # Git ignore rules
README.md                       # Project documentation (if exists)
```

### Agent Files
```
agents/
├── chat_agent.py              # Chat functionality
├── sql_agent.py               # SQL query processing
├── email_agent.py             # Email drafting
├── report_agent.py            # Report generation
└── voice_agent.py             # Voice processing (if exists)
```

### Orchestrator Files
```
orchestrator/
├── router.py                  # Intent detection & routing
└── graph.py                   # LangGraph workflow (if exists)
```

### Utility Files
```
utils/
├── db_connection.py           # Database connection
├── email_utils.py             # Email sending utilities
└── report_utils.py            # Report generation utilities
```

### Frontend Files
```
templates/
├── index.html                 # Main chat interface
└── dashboard.html             # Dashboard interface

static/
├── css/
│   └── style.css              # Styling
├── js/
│   ├── chat/
│   │   ├── chatCore.js        # Core chat logic
│   │   ├── chatUI.js          # UI rendering
│   │   ├── chatUtils.js       # Utilities
│   │   ├── chatAudio.js       # Audio handling
│   │   ├── chatEmail.js       # Email handling
│   │   ├── chatReport.js      # Report handling
│   │   └── chatUpload.js      # Document upload
│   ├── dashboard.js           # Dashboard logic
│   └── main.js                # Initialization
└── favicon.ico                # (if exists)
```

### Documentation Files
```
PHASE5_FIXES.md                # Phase 5 bug fixes documentation
```

### Data Structure Files (Empty)
```
data/
└── .gitkeep                   # Keep folder structure

reports/
└── .gitkeep                   # Keep folder structure

charts/
└── .gitkeep                   # Keep folder structure

uploads/
└── .gitkeep                   # Keep folder structure

static/audio/
└── .gitkeep                   # Keep folder structure
```

## Files NOT to Upload (Already in .gitignore)

❌ **Do NOT upload:**
- `.env` - Contains API keys and secrets
- `venv/` or `ENV/` - Virtual environment
- `__pycache__/` - Python bytecode
- `*.pyc` - Compiled Python files
- `data/pins.json` - User data
- `reports/*.pdf` - Generated reports
- `charts/*.png` - Generated charts
- `uploads/*` - User uploaded files
- `static/audio/*.mp3` - Generated audio
- `*.log` - Log files
- `.vscode/` or `.idea/` - IDE settings

## Git Commands

### Initialize Repository (if not done)
```powershell
git init
git add .
git commit -m "Initial commit: OmniAI multi-agent system with dashboard"
```

### Add Remote and Push
```powershell
# Add your GitHub repository
git remote add origin https://github.com/yourusername/OmniAI.git

# Push to GitHub
git branch -M main
git push -u origin main
```

### If Repository Already Exists
```powershell
# Add all files
git add .

# Commit with message
git commit -m "Phase 5: Dashboard integration with pinning, chat persistence, and bug fixes"

# Push to remote
git push
```

## Create .gitkeep Files

Run these commands to create empty placeholder files:

```powershell
# Create .gitkeep files for empty directories
New-Item -ItemType File -Path "data\.gitkeep" -Force
New-Item -ItemType File -Path "reports\.gitkeep" -Force
New-Item -ItemType File -Path "charts\.gitkeep" -Force
New-Item -ItemType File -Path "uploads\.gitkeep" -Force
New-Item -ItemType File -Path "static\audio\.gitkeep" -Force
```

## Environment Variables Setup

Create a `.env.example` file (safe to upload) with template:

```env
# Gemini API
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.0-flash

# ElevenLabs API
ELEVENLABS_API_KEY=your_api_key_here

# Vanna.ai Configuration
VANNA_API_KEY=your_api_key_here
VANNA_MODEL=your_model_name

# Database Configuration
DB_TYPE=mysql
DB_HOST=localhost
DB_PORT=3306
DB_NAME=your_database
DB_USER=your_username
DB_PASSWORD=your_password

# Email Configuration (Gmail)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

## Verify Before Pushing

Check what will be committed:
```powershell
git status
git diff
```

Check if `.env` is ignored:
```powershell
git check-ignore .env
# Should output: .env
```

## File Count Estimate

You should have approximately:
- **45-50 files** to commit
- Main categories:
  - Python files: ~10 files
  - JavaScript files: ~10 files
  - HTML/CSS: ~3 files
  - Documentation: ~2-3 files
  - Config: ~2 files
  - .gitkeep placeholders: ~5 files

## Post-Upload Checklist

After pushing to Git:
1. ✅ Check repository on GitHub/GitLab
2. ✅ Verify `.env` is NOT visible
3. ✅ Check README displays correctly
4. ✅ Verify folder structure is maintained
5. ✅ Test clone on different machine
6. ✅ Add repository description and topics
7. ✅ Consider adding LICENSE file

## Important Notes

⚠️ **Security:**
- NEVER commit `.env` file with real API keys
- Double-check `.gitignore` is working
- Use `git check-ignore` to verify sensitive files are ignored

📝 **Documentation:**
- Update README with setup instructions
- Include API key setup guide
- Add screenshots (optional)

🔧 **Maintenance:**
- Commit frequently with clear messages
- Use branches for new features
- Tag releases (v1.0.0, v2.0.0, etc.)
