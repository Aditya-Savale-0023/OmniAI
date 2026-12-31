# Phase 4 - Report Generation Implementation Plan

## ✅ Completed
- utils/report_utils.py - PDF generation with ReportLab

## 🔄 Remaining Implementation

### Core Concept
When user says "generate report" after viewing SQL results, the system will:
1. Capture the **last SQL response** (summary + chart + table)
2. Show **preview** with "Generate PDF" button (like email confirmation)
3. On confirmation → Generate PDF and provide download link

---

## File-by-File Implementation

### 1. agents/report_agent.py

```python
import os
import logging
from typing import Dict, Any
from utils.report_utils import generate_pdf_report

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Store last SQL response for report generation
last_sql_response = {}

def store_sql_response(response: Dict[str, Any]):
    """Store the last SQL response for potential report generation"""
    global last_sql_response
    last_sql_response = response
    logger.info(f"[ReportAgent] Stored SQL response for report generation")

def report_agent_node(input_data: dict) -> dict:
    """
    Generate report preview or final PDF.
    Phase 4: Report generation from previous SQL results.
    
    Args:
        input_data (dict): {'prompt': str, 'confirm': bool (optional)}
        
    Returns:
        dict: {'status': 'success', 'preview': dict} or {'status': 'success', 'pdf_path': str}
    """
    try:
        prompt = input_data.get('prompt', '')
        confirm = input_data.get('confirm', False)
        
        logger.info(f"[ReportAgent] Phase 4 - Report request: {prompt[:50]}...")
        
        # Check if we have previous SQL data
        if not last_sql_response or not last_sql_response.get('data'):
            return {
                'status': 'error',
                'error': 'No data available to generate report. Please run a query first.',
                'text': '❌ No data available for report generation. Please run a query first.'
            }
        
        # If not confirmed, return preview
        if not confirm:
            logger.info("[ReportAgent] Returning report preview")
            
            preview = {
                'title': last_sql_response.get('title', 'Data Report'),
                'summary': last_sql_response.get('summary', ''),
                'sql': last_sql_response.get('sql', ''),
                'data_count': len(last_sql_response.get('data', [])),
                'has_chart': last_sql_response.get('chart_html') is not None
            }
            
            return {
                'status': 'success',
                'preview': preview,
                'text': '📄 **Report Preview**\n\nI\'ve prepared a report with the data from your last query. Review and click "Generate PDF" to download.'
            }
        
        # Generate PDF
        else:
            logger.info("[ReportAgent] Generating PDF report")
            
            # Extract data from last response
            title = last_sql_response.get('title', 'Data Report')
            summary = last_sql_response.get('summary')
            data = last_sql_response.get('data')
            sql = last_sql_response.get('sql')
            chart_path = last_sql_response.get('chart_path')  # We need to save chart
            
            # Generate PDF
            pdf_path = generate_pdf_report(
                title=title,
                summary=summary,
                data=data,
                chart_path=chart_path,
                sql=sql
            )
            
            if pdf_path:
                logger.info(f"[ReportAgent] ✅ PDF generated: {pdf_path}")
                return {
                    'status': 'success',
                    'pdf_path': pdf_path,
                    'text': '✅ Report generated successfully! Click below to download.'
                }
            else:
                return {
                    'status': 'error',
                    'error': 'Failed to generate PDF',
                    'text': '❌ Failed to generate PDF report.'
                }
                
    except Exception as e:
        logger.error(f"[ReportAgent] Error: {str(e)}")
        return {
            'status': 'error',
            'error': str(e),
            'text': f'❌ Error generating report: {str(e)}'
        }
```

### 2. Update agents/sql_agent.py

Add at the end of `sql_agent_node()`:

```python
# Store response for potential report generation
if response['status'] == 'success' and response.get('data'):
    from agents.report_agent import store_sql_response
    store_sql_response({
        'title': f"Query Results - {message[:50]}",
        'summary': summary,
        'data': data,
        'sql': sql,
        'chart_html': chart_html,
        'chart_path': None  # Will be set when chart is saved
    })
    
return response
```

### 3. Update orchestrator/router.py

Add to intent detection examples:

```python
f"- Input: 'generate report', Output: {{\"intent\": \"report\", \"parameters\": {{\"prompt\": \"generate report\"}}}}\\n"
f"- Input: 'export to PDF', Output: {{\"intent\": \"report\", \"parameters\": {{\"prompt\": \"export to PDF\"}}}}\\n"
f"- Input: 'download report', Output: {{\"intent\": \"report\", \"parameters\": {{\"prompt\": \"download report\"}}}}\\n"
```

Add routing logic:

```python
elif intent == 'report':
    logger.info(f"[Router] Routing to Report agent")
    report_input = {
        'prompt': parameters.get('prompt', message),
        'confirm': parameters.get('confirm', False)
    }
    return report_agent_node(report_input)
```

Add import:

```python
from agents.report_agent import report_agent_node
```

### 4. Update orchestrator/graph.py

Add report node:

```python
from agents.report_agent import report_agent_node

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

# In build_chat_graph():
workflow.add_node("report", report_node)
workflow.add_edge("report", END)
```

### 5. Update app.py

Add endpoints:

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
        
        logger.info(f"[/generate_report] Confirm: {confirm}")
        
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

### 6. static/js/chat/chatReport.js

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
                const filename = result.pdf_path.split('/').pop();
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

### 7. Update static/js/chat/chatUI.js

Add method:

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

### 8. Update static/js/chat/chatCore.js

Add after email handling:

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

### 9. Update templates/index.html

Add after chatEmail.js:

```html
<!-- 5. Report Module (Phase 4) -->
<script src="/static/js/chat/chatReport.js"></script>
```

### 10. Update static/js/main.js

Add after ChatEmail init:

```javascript
// 5. Initialize report module (Phase 4)
if (window.ChatReport) {
    window.ChatReport.init();
    console.log('[Main] ✓ ChatReport initialized');
} else {
    console.error('[Main] ✗ ChatReport not loaded');
}
```

Update version:

```javascript
window.App = {
    version: '4.0.0 - Phase 4 (Report Generation)',
    reinitialize: initializeApp
};
```

### 11. Update static/css/style.css

Add styles:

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
}

.report-field strong {
    display: block;
    margin-bottom: 5px;
    color: #555;
}

.report-title-input {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid #ddd;
    border-radius: 6px;
    font-size: 14px;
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

## User Flow

1. User runs SQL query: "Show me districts and their recharge"
2. System shows: Summary + Chart + Table
3. User says: "Generate report" or "Export to PDF"
4. System shows: **Report Preview** with:
   - Editable title
   - Summary included ✓
   - Chart included ✓
   - Data table (65 rows)
   - SQL query included ✓
   - **"Generate PDF" button**
5. User clicks: "Generate PDF"
6. System: Generates PDF and downloads automatically
7. User receives: Professional PDF with all content

---

## Testing

```
# Step 1: Run query
"Show me all districts and their total annual recharge"

# Step 2: Request report
"Generate a report"

# Step 3: Review preview and click "Generate PDF"

# Step 4: PDF downloads automatically!
```

---

## Next Steps

1. Implement files in order (report_agent.py → router.py → graph.py → app.py)
2. Implement frontend (chatReport.js → chatUI.js → chatCore.js)
3. Update HTML and CSS
4. Test the complete flow

The system is designed for minimal user effort - just say "generate report" after any query!
