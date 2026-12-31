# Phase 5 - Dashboard Integration: Bug Fixes

## Issues Fixed

### 1. Empty Pinned Charts
**Problem:** Charts were pinned but showed empty in dashboard.

**Root Cause:** Chart data (`chart_data`) was not being extracted and included in the SQL agent response.

**Solution:**
- Modified `agents/sql_agent.py` to extract Plotly chart data (data + layout) from figure
- Added `chart_data` field to SQL agent response alongside `chart_html`
- Chart data is now properly serialized as JSON and passed to frontend
- Frontend `chatCore.js` extracts this data when pinning

**Files Modified:**
- `agents/sql_agent.py`: Lines 461-540 (added chart_data extraction)
- `static/js/chat/chatCore.js`: Added debug logging to trace data flow

### 2. Lost Chat History on Navigation
**Problem:** Moving between chat interface and dashboard cleared all chat messages.

**Root Cause:** Chat messages were only stored in memory (DOM), not persisted to storage.

**Solution:**
- Added `saveChatHistory()` function to save messages to localStorage
- Added `restoreChatHistory()` function to restore messages on page load
- Messages are saved whenever user/bot messages are added
- Each message is tagged with `data-type` and `data-content` attributes
- On init, ChatUI restores all saved messages from localStorage

**Files Modified:**
- `static/js/chat/chatUI.js`: Added chat persistence (lines 26-334)

## Testing Instructions

### Test 1: Verify Chat Persistence
1. Open chat interface at `http://localhost:5000/`
2. Send a few messages (e.g., "Hello", "What districts have highest recharge?")
3. Wait for responses
4. Navigate to Dashboard using header link
5. Navigate back to Chat
6. **Expected:** All previous messages should still be visible

### Test 2: Verify Chart Pinning with Data
1. Clear old broken pins (already done)
2. Open browser console (F12) to see debug logs
3. Ask SQL question: "Show me top 5 districts by annual recharge"
4. Wait for chart to appear
5. Click "📌 Pin to Dashboard" button
6. Check console for logs showing:
   - `chart_data exists: true`
   - `chart_data.data: [...]` (array with data)
   - `chart_data.layout: {...}` (object with layout)
   - `Prepared pinData: {...}` (should have plotly_data and plotly_layout)
7. Navigate to Dashboard
8. **Expected:** Chart should render correctly with data

### Test 3: Verify Dashboard Charts Render
1. With pinned charts in dashboard
2. Open Dashboard at `http://localhost:5000/dashboard`
3. Check browser console for:
   - `[Dashboard] Loaded X pins`
   - `[Dashboard] Chart rendered for pin <id>`
4. **Expected:** Charts display with interactive Plotly controls

## Debug Mode

To see detailed pin data flow:
1. Open browser console (F12)
2. Pin a chart
3. Look for these console logs:
   ```
   [ChatCore] Pinning chart to dashboard
   [ChatCore] Full result object: {...}
   [ChatCore] chart_data exists: true
   [ChatCore] chart_data.data: [...]
   [ChatCore] Prepared pinData: {...}
   [ChatCore] Pinned successfully: <pin_id>
   ```

If `chart_data exists: false`, check server logs for SQL agent errors.

## Known Limitations

1. **Simple Text Messages:** Only simple text messages are persisted. Complex UI elements (charts, tables, email drafts) are NOT restored on refresh. This is intentional to avoid complexity.

2. **LocalStorage Limits:** Browser localStorage has ~5-10MB limit. Very long chat histories may hit this limit.

3. **Chart Data Size:** Large datasets in charts may cause slow pinning. Consider data sampling for very large results.

## Restart Flask Server

After making these changes, restart the Flask server:

```powershell
# Stop current server (Ctrl+C)
# Then restart
python app.py
```

## Clear Browser Cache

If issues persist:
1. Open browser DevTools (F12)
2. Go to Application tab
3. Clear Storage → Clear site data
4. Refresh page

## Rollback (If Needed)

If issues occur, old pins can be cleared:

```powershell
Set-Content -Path "data/pins.json" -Value '{"pins": []}'
```

Chat history can be cleared from browser console:
```javascript
localStorage.removeItem('chatHistory');
localStorage.removeItem('chatContext');
```
