# OmniAI - Phase 1 Quick Start

## Start the Application

```powershell
python app.py
```

Open: http://localhost:5000

## Test Checklist

### ✅ Text Chat
1. Type: "Tell me a joke"
2. Press Enter
3. ✓ Message appears on right
4. ✓ Response appears on left
5. ✓ NO audio plays

### ✅ Voice Chat
1. Click 🎤 button
2. Allow microphone
3. Speak: "Tell me a joke"
4. Click 🎤 again to stop
5. ✓ Message transcribed
6. ✓ Response appears
7. ✓ Audio PLAYS automatically

### ✅ Context Memory
1. Send: "My name is John"
2. Send: "What's my name?"
3. ✓ Bot remembers "John"

### ✅ SQL Query (Phase 2)
1. Type: "Show me all districts"
2. Press Enter
3. ✓ SQL query generated
4. ✓ Data table appears
5. ✓ May show chart

### ✅ Chart Visualization (Phase 2)
1. Type: "Show total annual recharge by district"
2. Press Enter
3. ✓ SQL query executed
4. ✓ Data table with results
5. ✓ Interactive Plotly chart displayed
6. ✓ Can zoom, pan, hover on chart

## Expected Behavior

| Action | Text Input | Voice Input |
|--------|-----------|-------------|
| Send message | ✓ | ✓ |
| Get response | ✓ | ✓ |
| TTS plays | ✗ | ✓ |

**Key Rule**: TTS only plays for voice input, NOT typed messages!

## Log Tags

**Frontend Console (F12):**
- `[Main]` - App initialization
- `[ChatUI]` - UI updates
- `[ChatCore]` - API calls
- `[ChatAudio]` - Voice/audio
- `[ChatUtils]` - Utilities

**Backend Terminal:**
- `[/chat]` - Chat endpoint
- `[/stt]` - Speech-to-text
- `[TTS]` - Text-to-speech
- `[Router]` - Message routing
- `[ChatAgent]` - Gemini responses
- `[SQLAgent]` - SQL query processing (Phase 2)
- `[SQLNode]` - LangGraph SQL node (Phase 2)

## Files Structure

```
OmniAI/
├── app.py                           # Flask server
├── orchestrator/
│   ├── router.py                    # Message routing
│   └── graph.py                     # LangGraph workflow
├── agents/
│   └── chat_agent.py               # Gemini chat
├── templates/
│   └── index.html                   # Chat UI
├── static/
│   ├── css/style.css               # Styling
│   └── js/
│       ├── main.js                  # Init
│       └── chat/
│           ├── chatCore.js          # API calls
│           ├── chatUI.js            # Rendering
│           ├── chatAudio.js         # Voice
│           └── chatUtils.js         # Utils
└── .env                             # API keys
```

## Troubleshooting

**No response?**
- Check backend logs for errors
- Verify GEMINI_API_KEY in .env

**Voice not working?**
- Use Chrome/Edge browser
- Allow microphone permissions
- Check ELEVENLABS_API_KEY in .env

**No audio playing?**
- Only plays for voice input
- Check static/audio/response.mp3 created
- Check browser audio not muted

## Documentation

- `PHASE1_SUMMARY.md` - Complete implementation details
- `PHASE1_TEST.md` - Comprehensive testing guide
- `WARP.md` - Development guidelines
- `README.md` - Project overview

---

**Phase 1**: ✅ Chat Interface Complete
**Phase 2**: ✅ SQL Agent with Charts Complete
**Next**: Phase 3 - Email Agent
