# Phase 3 Implementation - To Continue

## ✅ Completed So Far

1. **agents/email_agent.py** - Created with Gemini-powered draft generation
2. **utils/email_utils.py** - Updated with Phase 3 logging
3. **orchestrator/router.py** - Email intent detection enabled

## 🔄 Remaining Tasks

### 1. Update orchestrator/graph.py
Add EmailNode to the LangGraph workflow

```python
# Add to imports
from agents.email_agent import email_agent_node

# Add email_node function
def email_node(state: ChatState) -> ChatState:
    """Email automation node - Phase 3"""
    logger.info(f"[EmailNode] Processing email request: {state['message'][:50]}...")
    response = email_agent_node({'prompt': state['message']})
    logger.info(f"[EmailNode] Email agent returned status: {response.get('status')}")
    state['response'] = response
    return state

# Update build_chat_graph()
workflow.add_node("email", email_node)
workflow.add_edge("email", END)
```

### 2. Add /send_email endpoint to app.py

```python
@app.route('/send_email', methods=['POST'])
def send_email_route():
    """
    Send an email draft. Phase 3: Email automation endpoint.
    """
    try:
        data = request.get_json()
        to_email = data.get('to_email', '')
        subject = data.get('subject', '')
        body = data.get('body', '')
        
        logger.info(f"[/send_email] Sending email to: {to_email}")
        
        if not to_email or not subject or not body:
            return jsonify({'status': 'error', 'error': 'Missing required fields'}), 400
        
        # Import send_email from utils
        from utils.email_utils import send_email
        
        # Send email
        success = send_email(to_email, subject, body)
        
        if success:
            logger.info(f"[/send_email] Email sent successfully")
            return jsonify({'status': 'success', 'message': 'Email sent successfully'})
        else:
            logger.error(f"[/send_email] Failed to send email")
            return jsonify({'status': 'error', 'error': 'Failed to send email'}), 500
            
    except Exception as e:
        logger.error(f"[/send_email] Error: {str(e)}")
        return jsonify({'status': 'error', 'error': str(e)}), 500
```

### 3. Create static/js/chat/chatEmail.js

```javascript
/**
 * chatEmail.js - Email draft handling and sending
 * Phase 3: Email automation frontend
 */

const ChatEmail = {
    currentDraft: null,

    init() {
        console.log('[ChatEmail] Email module initialized');
    },

    /**
     * Store current email draft
     */
    setDraft(draft) {
        this.currentDraft = draft;
        console.log('[ChatEmail] Draft stored:', draft);
    },

    /**
     * Send email via backend
     */
    async sendEmail(to, subject, body) {
        console.log(`[ChatEmail] Sending email to: ${to}`);
        
        try {
            const response = await fetch('/send_email', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    to_email: to,
                    subject: subject,
                    body: body
                })
            });
            
            const result = await response.json();
            console.log('[ChatEmail] Send result:', result);
            
            if (result.status === 'success') {
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage('✅ Email sent successfully!', 'success');
                }
                return true;
            } else {
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage(`❌ Failed to send email: ${result.error}`, 'error');
                }
                return false;
            }
        } catch (error) {
            console.error('[ChatEmail] Error sending email:', error);
            if (window.ChatUI) {
                window.ChatUI.addSystemMessage('❌ Error sending email', 'error');
            }
            return false;
        }
    }
};

window.ChatEmail = ChatEmail;
```

### 4. Update static/js/chat/chatCore.js

Add email response handling to `handleSuccessResponse`:

```javascript
// After chart handling, add:
// Phase 3: Handle email draft response
if (result.draft) {
    console.log('[ChatCore] Email draft received');
    if (window.ChatUI) {
        window.ChatUI.addEmailDraft(result.draft);
    }
    if (window.ChatEmail) {
        window.ChatEmail.setDraft(result.draft);
    }
}
```

### 5. Update static/js/chat/chatUI.js

Add email draft rendering method:

```javascript
/**
 * Add email draft with send button
 * Phase 3: Display email draft in chat
 */
addEmailDraft(draft) {
    console.log('[ChatUI] Adding email draft');
    
    const draftContainer = document.createElement('div');
    draftContainer.className = 'email-draft-container';
    
    draftContainer.innerHTML = `
        <div class="email-draft">
            <div class="email-draft-header">📧 Email Draft</div>
            <div class="email-field">
                <strong>To:</strong> 
                <input type="email" class="email-to-input" value="${draft.to_email || ''}" 
                       placeholder="Enter recipient email" />
            </div>
            <div class="email-field">
                <strong>Subject:</strong> 
                <input type="text" class="email-subject-input" value="${draft.subject}" readonly />
            </div>
            <div class="email-field">
                <strong>Body:</strong>
                <textarea class="email-body-input" readonly>${draft.body}</textarea>
            </div>
            <div class="email-actions">
                <button class="btn-send-email">Send Email</button>
                <button class="btn-edit-email">Edit Draft</button>
            </div>
        </div>
    `;
    
    this.messageArea.appendChild(draftContainer);
    
    // Add event listeners
    const sendBtn = draftContainer.querySelector('.btn-send-email');
    const editBtn = draftContainer.querySelector('.btn-edit-email');
    const toInput = draftContainer.querySelector('.email-to-input');
    
    sendBtn.addEventListener('click', async () => {
        const to = toInput.value.trim();
        if (!to) {
            this.addSystemMessage('Please enter recipient email', 'error');
            return;
        }
        
        sendBtn.disabled = true;
        sendBtn.textContent = 'Sending...';
        
        const success = await window.ChatEmail.sendEmail(
            to,
            draft.subject,
            draft.body
        );
        
        if (success) {
            sendBtn.textContent = '✓ Sent';
            sendBtn.classList.add('sent');
        } else {
            sendBtn.disabled = false;
            sendBtn.textContent = 'Send Email';
        }
    });
    
    this.scrollToBottom();
    console.log('[ChatUI] Email draft added');
},
```

### 6. Update static/css/style.css

Add email draft styles:

```css
/* Phase 3: Email Draft Styles */
.email-draft-container {
    margin: 15px 0;
}

.email-draft {
    background: white;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    border-left: 4px solid #667eea;
}

.email-draft-header {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 15px;
    color: #667eea;
}

.email-field {
    margin-bottom: 12px;
}

.email-field strong {
    display: block;
    margin-bottom: 5px;
    color: #555;
}

.email-to-input,
.email-subject-input {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid #ddd;
    border-radius: 6px;
    font-size: 14px;
}

.email-body-input {
    width: 100%;
    min-height: 150px;
    padding: 10px;
    border: 1px solid #ddd;
    border-radius: 6px;
    font-size: 14px;
    font-family: inherit;
    resize: vertical;
}

.email-actions {
    margin-top: 15px;
    display: flex;
    gap: 10px;
}

.btn-send-email,
.btn-edit-email {
    padding: 10px 20px;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    font-size: 14px;
    font-weight: 500;
    transition: all 0.3s;
}

.btn-send-email {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
}

.btn-send-email:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.btn-send-email:disabled {
    opacity: 0.6;
    cursor: not-allowed;
}

.btn-send-email.sent {
    background: #4caf50;
}

.btn-edit-email {
    background: #f5f5f5;
    color: #333;
}
```

### 7. Update templates/index.html

Add chatEmail.js script:

```html
<!-- After chatAudio.js -->
<script src="/static/js/chat/chatEmail.js"></script>
```

### 8. Update static/js/main.js

Initialize email module:

```javascript
// After ChatAudio init
if (window.ChatEmail) {
    window.ChatEmail.init();
    console.log('[Main] ✓ ChatEmail initialized');
} else {
    console.error('[Main] ✗ ChatEmail not loaded');
}
```

## Test Commands

Once completed, test with:
- "Draft an email to my manager about project status"
- "Write an email to hr@company.com requesting time off"
- "Compose an email asking about the meeting schedule"

## Expected Flow

1. User types email request
2. Router detects 'email' intent
3. Email agent generates draft
4. Frontend displays draft with send button
5. User clicks send
6. Email sent via SMTP
7. Success message displayed
