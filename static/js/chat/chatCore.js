/**
 * chatCore.js - Core chat functionality for /chat endpoint communication
 */

const ChatCore = {
    /**
     * Initialize core chat functionality
     */
    init() {
        console.log('[ChatCore] Initializing chat core');
    },

    /**
     * Send message to chat endpoint
     * @param {boolean} enableTTS - Whether to enable TTS for response (for voice input)
     */
    async sendMessage(enableTTS = false) {
        try {
            // Get message from input
            const message = window.ChatUI ? window.ChatUI.getInput() : '';
            
            if (!message) {
                console.log('[ChatCore] Empty message, ignoring');
                return;
            }
            
            console.log(`[ChatCore] Sending message: ${message.substring(0, 50)}... (TTS: ${enableTTS})`);
            
            // Store for history tracking
            this._lastUserMessage = message;
            
            // Add user message to UI
            if (window.ChatUI) {
                window.ChatUI.addUserMessage(message);
                window.ChatUI.clearInput();
                window.ChatUI.disableInput();
                window.ChatUI.showTypingIndicator();
            }
            
            // Add to context
            if (window.ChatUtils) {
                window.ChatUtils.addToContext('user', message);
            }
            
            // Get context for API call
            const context = window.ChatUtils ? window.ChatUtils.getContext() : [];
            
            // Send to backend
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    message: message,
                    context: context,
                    enable_tts: enableTTS
                })
            });
            
            const result = await response.json();
            console.log('[ChatCore] Response received:', result);
            
            // Hide typing indicator
            if (window.ChatUI) {
                window.ChatUI.hideTypingIndicator();
            }
            
            // Handle response
            if (result.status === 'success') {
                this.handleSuccessResponse(result, enableTTS);
            } else {
                this.handleErrorResponse(result);
            }
            
        } catch (error) {
            console.error('[ChatCore] Error sending message:', error);
            
            if (window.ChatUI) {
                window.ChatUI.hideTypingIndicator();
                window.ChatUI.addSystemMessage('Failed to send message. Please try again.', 'error');
                window.ChatUI.enableInput();
            }
        }
    },

    /**
     * Handle successful response from chat endpoint
     * @param {Object} result - Response data
     * @param {boolean} enableTTS - Whether TTS is enabled
     */
    handleSuccessResponse(result, enableTTS) {
        console.log('[ChatCore] Handling success response');
        console.log('[ChatCore] Response keys:', Object.keys(result));
        
        const responseText = result.text || 'No response received';
        
        // Track full exchange for persistence (user message was stored in _lastUserMessage)
        if (window.ChatUI && window.ChatUI._trackEntry) {
            window.ChatUI._trackEntry(this._lastUserMessage || '', result);
        }
        
        // Add bot message to UI
        if (window.ChatUI) {
            window.ChatUI.addBotMessage(responseText);
            
            // Phase 2: Handle SQL response with summary, data table and chart
            // Show summary first for quick insights
            if (result.summary) {
                console.log(`[ChatCore] Rendering AI summary`);
                window.ChatUI.addDataSummary(result.summary);
            }
            
            if (result.data && result.show_table) {
                console.log(`[ChatCore] Rendering data table with ${result.data.length} rows`);
                window.ChatUI.addDataTable(result.data, result.sql);
            }
            
            if (result.chart_html) {
                console.log(`[ChatCore] Rendering Plotly chart (${result.chart_html.length} chars)`);
                window.ChatUI.addChart(result.chart_html);
                
                // Phase 5: Add pin button if pin_option is true
                if (result.pin_option) {
                    console.log('[ChatCore] Adding pin button to chart');
                    this.addPinButton(result, 'chart');
                }
            }
            
            // Phase 3: Handle email draft response
            if (result.draft) {
                console.log('[ChatCore] Email draft received');
                window.ChatUI.addEmailDraft(result.draft);
                // Draft is stored in addEmailDraft via setDraft
            }
            
            // Phase 4: Handle report preview response
            if (result.preview) {
                console.log('[ChatCore] Report preview received');
                window.ChatUI.addReportPreview(result.preview);
                if (window.ChatReport) {
                    window.ChatReport.setPreview(result.preview);
                }
            }
            
            window.ChatUI.enableInput();
        }
        
        // Add to context
        if (window.ChatUtils) {
            window.ChatUtils.addToContext('assistant', responseText);
        }
        
        // Play TTS audio if available and enabled
        if (enableTTS && result.audio_url && window.ChatAudio) {
            console.log(`[ChatCore] Playing TTS audio: ${result.audio_url}`);
            window.ChatAudio.playTTS(result.audio_url);
        }
    },

    /**
     * Handle error response from chat endpoint
     * @param {Object} result - Error response data
     */
    handleErrorResponse(result) {
        console.error('[ChatCore] Error response:', result);
        
        const errorMessage = result.error || 'An error occurred';
        
        if (window.ChatUI) {
            window.ChatUI.addSystemMessage(`Error: ${errorMessage}`, 'error');
            window.ChatUI.enableInput();
        }
    },

    /**
     * Add pin button with dashboard dropdown to chart or report
     * @param {Object} result - Response data containing chart/report info
     * @param {string} type - Type of content ('chart' or 'report')
     */
    addPinButton(result, type) {
        try {
            const messageArea = document.getElementById('messageArea');
            if (!messageArea) return;
            
            const lastMessage = messageArea.lastElementChild;
            if (!lastMessage) return;
            
            const uid = 'pin-' + Date.now();
            
            // Create pin button with hidden popover
            const pinContainer = document.createElement('div');
            pinContainer.className = 'action-buttons';
            pinContainer.innerHTML = `
                <div class="pin-dropdown-wrapper" id="${uid}">
                    <button class="pin-chart-btn" data-type="${type}" title="Pin to Dashboard">
                        📌 Pin to Dashboard
                    </button>
                    <div class="pin-board-popover" style="display:none;">
                        <div class="pin-board-popover-header">Choose a Dashboard</div>
                        <div class="pin-board-list">
                            <div class="pin-board-loading">Loading dashboards…</div>
                        </div>
                    </div>
                </div>
            `;
            
            lastMessage.appendChild(pinContainer);
            
            const wrapper = pinContainer.querySelector('.pin-dropdown-wrapper');
            const pinBtn = pinContainer.querySelector('.pin-chart-btn');
            const popover = pinContainer.querySelector('.pin-board-popover');
            const listEl = pinContainer.querySelector('.pin-board-list');
            
            // Toggle popover on button click
            if (pinBtn) {
                pinBtn.addEventListener('click', async (e) => {
                    e.stopPropagation();
                    const isOpen = popover.style.display !== 'none';
                    // Close any other open popovers
                    document.querySelectorAll('.pin-board-popover').forEach(p => p.style.display = 'none');
                    if (isOpen) {
                        popover.style.display = 'none';
                        return;
                    }
                    popover.style.display = 'block';
                    // Load boards
                    await this._loadBoardsIntoPopover(listEl, result, type, popover);
                });
            }
            
            // Close popover on outside click
            const closeHandler = (e) => {
                if (!wrapper.contains(e.target)) {
                    popover.style.display = 'none';
                }
            };
            document.addEventListener('click', closeHandler);
            
            console.log('[ChatCore] Pin button with popover selector added');
        } catch (error) {
            console.error('[ChatCore] Error adding pin button:', error);
        }
    },

    /**
     * Load available dashboards into the popover list
     */
    async _loadBoardsIntoPopover(listEl, result, type, popover) {
        try {
            listEl.innerHTML = '<div class="pin-board-loading">Loading…</div>';
            const res = await fetch('/api/dashboard/boards');
            const data = await res.json();
            const boards = data.dashboards || [];
            if (boards.length === 0) {
                listEl.innerHTML = '<div class="pin-board-loading">No dashboards found</div>';
                return;
            }
            listEl.innerHTML = boards.map(b =>
                `<button class="pin-board-option" data-board-id="${b.id}">
                    <span class="pin-board-icon">${b.icon || '📊'}</span>
                    <span class="pin-board-name">${b.name}</span>
                </button>`
            ).join('');
            
            // Attach click handlers to each board option
            listEl.querySelectorAll('.pin-board-option').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    const boardId = btn.dataset.boardId;
                    popover.style.display = 'none';
                    this.pinToDashboard(result, type, boardId);
                });
            });
        } catch (e) {
            listEl.innerHTML = '<div class="pin-board-loading">Failed to load</div>';
            console.error('[ChatCore] Failed to load dashboards:', e);
        }
    },
    
    /**
     * Pin chart or report to a specific dashboard
     * @param {Object} result - Response data containing chart/report info
     * @param {string} type - Type of content ('chart' or 'report')
     * @param {string} dashboardId - Target dashboard ID
     */
    async pinToDashboard(result, type, dashboardId) {
        try {
            console.log(`[ChatCore] Pinning ${type} to dashboard: ${dashboardId}`);
            
            // Extract chart data
            let pinData = {};
            let title = 'Untitled';
            
            if (type === 'chart' && result.chart_data) {
                pinData = {
                    plotly_data: result.chart_data.data || [],
                    plotly_layout: result.chart_data.layout || {},
                    sql: result.sql || '',
                    summary: result.summary || ''
                };
                title = result.chart_data.layout?.title?.text || result.summary?.substring(0, 50) || 'Data Chart';
            } else if (type === 'report' && result.preview) {
                pinData = result.preview;
                title = result.preview.title || 'Data Report';
            } else {
                console.error('[ChatCore] No chart_data found in result!');
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage('Error: Chart data not available', 'error');
                }
                return;
            }
            
            // Send pin request to new multi-dashboard API
            const response = await fetch('/api/dashboard/pins', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    title: title,
                    pin_type: type,
                    data: pinData,
                    query: result.sql || '',
                    dashboard_id: dashboardId
                })
            });
            
            const pinResult = await response.json();
            
            if (response.ok) {
                console.log('[ChatCore] Pinned successfully:', pinResult);
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage('📌 Pinned to dashboard!', 'success');
                }
            } else {
                console.error('[ChatCore] Failed to pin:', pinResult);
                if (window.ChatUI) {
                    window.ChatUI.addSystemMessage(pinResult.detail || 'Failed to pin item', 'error');
                }
            }
            
        } catch (error) {
            console.error('[ChatCore] Error pinning to dashboard:', error);
            if (window.ChatUI) {
                window.ChatUI.addSystemMessage('Error pinning item', 'error');
            }
        }
    },

    /**
     * Clear chat history
     */
    clearChat() {
        console.log('[ChatCore] Clearing chat');
        
        if (window.ChatUI) {
            window.ChatUI.clearMessages();
            window.ChatUI._chatEntries = [];
            sessionStorage.removeItem('chatHistory_v2');
        }
        
        if (window.ChatUtils) {
            window.ChatUtils.clearContext();
        }
        
        console.log('[ChatCore] Chat cleared');
    }
};

// Export for use in other modules
window.ChatCore = ChatCore;
