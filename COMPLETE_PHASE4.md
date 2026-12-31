# Complete Phase 4 Implementation - Remaining Files

## ✅ Already Done
- utils/report_utils.py ✓
- agents/report_agent.py ✓
- agents/sql_agent.py (updated) ✓
- orchestrator/router.py (updated) ✓

## 🔄 Apply These Changes

### 1. orchestrator/graph.py

Add after email_node function:

```python
def report_node(state: ChatState) -> ChatState:
    """
    LangGraph node for report generation.
    Phase 4: PDF report generation from SQL results.
    """
    try:
        logger.info(f"[ReportNode] Processing report request: {state['message'][:50]}...")
        message = state.get('message', '')
        
        # Call report agent
        response = report_agent_node({'prompt': message})
        logger.info(f"[ReportNode] Report agent returned status: {response.get('status')}")
        
        state['response'] = response
        return state
        
    except Exception as e:
        logger.error(f"[ReportNode] Error in report node: {str(e)}")
        state['response'] = {'status': 'error', 'error': f'Report node error: {str(e)}'}
        return state
```

Add import at top:

```python
from agents.report_agent import report_agent_node
```

In `build_chat_graph()` function, add after other nodes:

```python
workflow.add_node("report", report_node)
workflow.add_edge("report", END)
```

Update log messages from "Phase 3" to "Phase 4".

### 2. app.py

Add after `/modify_email` endpoint:

```python
@app.route('/generate_report', methods=['POST'])
def generate_report_route():
    """
    Generate PDF report from last SQL query.
    Phase 4: Report generation endpoint.
    """
    try:
        data = request.get_json()
        confirm = data.get('confirm', False)
        title = data.get('title', 'Data Report')
        
        logger.info(f"[/generate_report] Confirm: {confirm}, Title: {title[:30]}...")
        
        # Import report agent
        from agents.report_agent import report_agent_node
        
        # Call report agent
        result = report_agent_node({'prompt': title, 'confirm': confirm})
        
        logger.info(f"[/generate_report] Result status: {result.get('status')}")
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"[/generate_report] Error: {str(e)}")
        return jsonify({'status': 'error', 'error': str(e)}), 500

@app.route('/download_report/<path:filename>', methods=['GET'])
def download_report(filename):
    """
    Download generated PDF report.
    Phase 4: Report download endpoint.
    """
    try:
        from flask import send_file
        
        logger.info(f"[/download_report] Downloading: {filename}")
        
        # Security: Only allow files from reports directory
        if '..' in filename or filename.startswith('/'):
            return jsonify({'error': 'Invalid filename'}), 400
        
        filepath = os.path.join('reports', filename)
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
        
        return send_file(filepath, as_attachment=True)
        
    except Exception as e:
        logger.error(f"[/download_report] Error: {str(e)}")
        return jsonify({'error': str(e)}), 500
```

### 3. Create static/js/chat/chatReport.js

```javascript
/**
 * chatReport.js - Report generation and download
 * Phase 4: PDF report generation from SQL results
 */

const ChatReport = {
    currentPreview: null,

    init() {
        console.log('[ChatReport] Report module initialized');
    },

    /**
     * Store report preview
     */
    setPreview(preview) {
        this.currentPreview = preview;
        console.log('[ChatReport] Preview stored:', preview);
    },

    /**
     * Generate PDF report
     */
    async generateReport(title = 'Data Report') {
        console.log(`[ChatReport] Generating report: ${title}`);
        
        try {
            if (window.ChatUI) {
                window.ChatUI.addSystemMessage('🔄 Generating PDF report...', 'info');
            }
            
            const response = await fetch('/generate_report', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    confirm: true,
                    title: title
                })
            });
            
            const result = await response.json();
            console.log('[ChatReport] Generate result:', result);
            
            if (result.status === 'success' && result.pdf_path) {
                // Extract filename from path
                const filename = result.pdf_path.split('/').pop().split('\\').pop();
                const downloadUrl = `/download_report/${filename}`;
                
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage('✅ Report generated successfully!', 'success');
                }
                
                // Trigger download
                this.downloadFile(downloadUrl, filename);
                
                return true;
            } else {
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage(`❌ Failed: ${result.error}`, 'error');
                }
                return false;
            }
        } catch (error) {
            console.error('[ChatReport] Error generating report:', error);
            if (window.ChatUI) {
                window.ChatUI.addSystemMessage('❌ Error generating report', 'error');
            }
            return false;
        }
    },

    /**
     * Download file
     */
    downloadFile(url, filename) {
        console.log(`[ChatReport] Downloading: ${url}`);
        
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        console.log('[ChatReport] Download triggered');
    }
};

window.ChatReport = ChatReport;
```

### 4. Update static/js/chat/chatUI.js

Add this method after `addEmailDraft`:

```javascript
/**
 * Add report preview with generate button
 * Phase 4: Display report preview in chat
 */
addReportPreview(preview) {
    console.log('[ChatUI] Adding report preview');
    
    const previewContainer = document.createElement('div');
    previewContainer.className = 'report-preview-container';
    
    previewContainer.innerHTML = `
        <div class="report-preview">
            <div class="report-preview-header">📄 Report Preview</div>
            <div class="report-field">
                <strong>Title:</strong>
                <input type="text" class="report-title-input" 
                       value="${this.escapeHtml(preview.title)}" 
                       placeholder="Enter report title" />
            </div>
            <div class="report-field">
                <strong>Summary:</strong> ${preview.summary ? 'Included ✓' : 'Not available'}
            </div>
            <div class="report-field">
                <strong>Chart:</strong> ${preview.has_chart ? 'Included ✓' : 'Not available'}
            </div>
            <div class="report-field">
                <strong>Data Table:</strong> ${preview.data_count} rows
            </div>
            <div class="report-field">
                <strong>SQL Query:</strong> Included ✓
            </div>
            <div class="report-actions">
                <button class="btn-generate-report">Generate PDF</button>
            </div>
        </div>
    `;
    
    this.messageArea.appendChild(previewContainer);
    
    // Add event listener
    const generateBtn = previewContainer.querySelector('.btn-generate-report');
    const titleInput = previewContainer.querySelector('.report-title-input');
    
    generateBtn.addEventListener('click', async () => {
        const title = titleInput.value.trim() || 'Data Report';
        
        generateBtn.disabled = true;
        generateBtn.textContent = 'Generating...';
        
        const success = await window.ChatReport.generateReport(title);
        
        if (success) {
            generateBtn.textContent = '✓ Generated';
            generateBtn.classList.add('generated');
        } else {
            generateBtn.disabled = false;
            generateBtn.textContent = 'Generate PDF';
        }
    });
    
    this.scrollToBottom();
    console.log('[ChatUI] Report preview added');
},
```

### 5. Update static/js/chat/chatCore.js

Add after email draft handling (around line 117):

```javascript
// Phase 4: Handle report preview response
if (result.preview) {
    console.log('[ChatCore] Report preview received');
    if (window.ChatUI) {
        window.ChatUI.addReportPreview(result.preview);
    }
    if (window.ChatReport) {
        window.ChatReport.setPreview(result.preview);
    }
}
```

### 6. Update templates/index.html

Add after chatEmail.js script tag (around line 56):

```html
<!-- 5. Report Module (Phase 4) -->
<script src="/static/js/chat/chatReport.js"></script>
```

Update comment numbers accordingly.

### 7. Update static/js/main.js

Add after ChatEmail initialization (around line 48):

```javascript
// 5. Initialize report module (Phase 4)
if (window.ChatReport) {
    window.ChatReport.init();
    console.log('[Main] ✓ ChatReport initialized');
} else {
    console.error('[Main] ✗ ChatReport not loaded');
}
```

Update version string:

```javascript
window.App = {
    version: '4.0.0 - Phase 4 (Report Generation)',
    reinitialize: initializeApp
};
```

### 8. Update static/css/style.css

Add at the end before responsive design section:

```css
/* Phase 4: Report Preview Styles */
.report-preview-container {
    margin: 15px 0;
}

.report-preview {
    background: white;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    border-left: 4px solid #f093fb;
}

.report-preview-header {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 15px;
    color: #f093fb;
}

.report-field {
    margin-bottom: 12px;
    font-size: 14px;
}

.report-field strong {
    display: inline-block;
    margin-right: 8px;
    color: #555;
    min-width: 100px;
}

.report-title-input {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid #ddd;
    border-radius: 6px;
    font-size: 14px;
    margin-top: 5px;
}

.report-actions {
    margin-top: 15px;
    display: flex;
    gap: 10px;
}

.btn-generate-report {
    padding: 10px 20px;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    font-size: 14px;
    font-weight: 500;
    transition: all 0.3s;
    background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
    color: white;
}

.btn-generate-report:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(240, 147, 251, 0.4);
}

.btn-generate-report:disabled {
    opacity: 0.6;
    cursor: not-allowed;
}

.btn-generate-report.generated {
    background: #4caf50;
}
```

---

## 🧪 Testing

1. Run a SQL query:
   ```
   "Show me districts and their total annual recharge"
   ```

2. Say:
   ```
   "Generate report"
   ```

3. Review preview and click "Generate PDF"

4. PDF should download automatically!

---

## 📝 Summary

Phase 4 adds professional PDF report generation with:
- ✅ Report preview before generation
- ✅ Editable title
- ✅ AI summary included
- ✅ Interactive charts embedded
- ✅ Data tables (up to 50 rows)
- ✅ SQL query included
- ✅ Professional formatting
- ✅ Automatic download

Complete the implementation by applying all changes above in order!
