/**
 * Modal Handler Component
 * Handles modal interactions for ABA reports
 */

import { initializeSynchronizedScrolling, generateDiffHighlight, 
         disableBodyScroll, enableBodyScroll } from '../../utils/modal-utils.js';

/**
 * Escape HTML/XML content for safe display
 * @param {string} text - Text to escape
 * @returns {string} Escaped text
 */
function escapeHtml(text) {
    if (!text) return text;
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Initialize modal functionality
 */
export function initializeModalHandlers() {
    const modal = document.getElementById("detailModal");
    if (!modal) return;
    
    const modalTitle = document.getElementById("modalTitle");
    const modalBody = document.getElementById("modalBody");
    const closeBtn = document.getElementsByClassName("close")[0];
    
    // Initialize expand buttons
    initializeExpandButtons(modal, modalTitle, modalBody);
    
    // Initialize details buttons (event delegation)
    initializeDetailsButtons(modal, modalTitle, modalBody);
    
    // Initialize test name links
    initializeTestNameLinks();
    
    // Initialize note ID links
    initializeNoteIdLinks();
    
    // Close button handler
    if (closeBtn) {
        closeBtn.onclick = function() {
            closeModal(modal);
        };
    }
    
    // Click outside to close
    window.onclick = function(event) {
        if (event.target == modal) {
            closeModal(modal);
        }
    };
    
    // Escape key to close
    document.addEventListener('keydown', function(event) {
        if (event.key === 'Escape' && modal.style.display === 'block') {
            closeModal(modal);
        }
    });
}

/**
 * Initialize expand buttons
 */
function initializeExpandButtons(modal, modalTitle, modalBody) {
    const expandBtns = document.getElementsByClassName("expand-btn");
    
    for (let i = 0; i < expandBtns.length; i++) {
        expandBtns[i].addEventListener("click", function() {
            const type = this.getAttribute("data-type");
            const content = this.getAttribute("data-content");
            
            // Track analytics
            if (window.abaAnalytics) {
                window.abaAnalytics.trackModalOperation('expand_details', 'open', type, {
                    content_length: content ? content.length : 0
                });
            }
            
            if (type === "note") {
                showNoteDetails(modalTitle, modalBody, this);
            } else if (type === "scenario") {
                showScenarioDetails(modalTitle, modalBody, content);
            } else if (type === "log") {
                showLogDetails(modalTitle, modalBody, this, content);
            }
            
            modal.style.display = "block";
        });
    }
}

/**
 * Initialize details buttons with event delegation
 */
function initializeDetailsButtons(modal, modalTitle, modalBody) {
    document.addEventListener('click', function(event) {
        if (!event.target.classList.contains('details-btn')) return;
        
        event.preventDefault();
        const type = event.target.getAttribute("data-type");
        const content = event.target.getAttribute("data-content");
        const title = event.target.getAttribute("data-title") || "Details";
        
        // Track analytics
        if (window.abaAnalytics) {
            window.abaAnalytics.trackButtonClick('details', title, {
                content_type: type,
                content_length: content ? content.length : 0
            });
        }
        
        modalTitle.textContent = title;
        
        if (type === "log") {
            showSimpleLog(modalBody, content);
        } else if (type === "log-comparison") {
            showLogComparison(modalBody, event.target);
        } else if (type === "action-only") {
            showActionDetails(modalBody, event.target);
        } else if (type === "scenario") {
            showScenarioDetails(modalTitle, modalBody, content);
        }
        
        modal.style.display = "block";
    });
}

/**
 * Show note details in modal
 */
function showNoteDetails(modalTitle, modalBody, button) {
    const noteId = button.getAttribute("data-note-id");
    const noteTitle = button.getAttribute("data-note-title");
    const reason = button.getAttribute("data-reason");
    const source = button.getAttribute("data-source");
    
    modalTitle.textContent = "Note Details";
    modalBody.innerHTML = `
        <div class="detail-section">
            <h4>Note Information</h4>
            <div class="detail-grid">
                <div class="detail-item">
                    <strong>Note ID:</strong><br>
                    <a href="#" class="note-id-link" data-note-id="${noteId}">${noteId || "N/A"}</a>
                </div>
                <div class="detail-item">
                    <strong>Note Title:</strong><br>
                    ${noteTitle || "N/A"}
                </div>
                <div class="detail-item">
                    <strong>Reason:</strong><br>
                    ${reason || "N/A"}
                </div>
                <div class="detail-item">
                    <strong>Source:</strong><br>
                    ${source || "N/A"}
                </div>
            </div>
        </div>
    `;
}

/**
 * Show scenario details in modal
 */
function showScenarioDetails(modalTitle, modalBody, content) {
    modalTitle.textContent = "Scenario Details";
    
    const scenarios = parseScenarios(content);
    const scenarioHtml = buildScenarioHtml(scenarios);
    
    modalBody.innerHTML = scenarioHtml;
}

/**
 * Show log details in modal
 */
function showLogDetails(modalTitle, modalBody, button, content) {
    const title = button.getAttribute("data-title") || "Log Details";
    modalTitle.textContent = title;
    
    const escapedContent = escapeHtml(content) || "No log content available";
    modalBody.innerHTML = '<div class="modal-body-scrollable"><pre>' + escapedContent + '</pre></div>';
}

/**
 * Show simple log in modal
 */
function showSimpleLog(modalBody, content) {
    const escapedContent = escapeHtml(content) || "No log content available";
    modalBody.innerHTML = '<div class="modal-body-scrollable"><pre>' + escapedContent + '</pre></div>';
}

/**
 * Show log comparison in modal
 */
function showLogComparison(modalBody, button) {
    const actualLog = button.getAttribute("data-actual-log");
    const comparedLog = button.getAttribute("data-compared-log");
    
    const escapedActualLog = escapeHtml(actualLog) || "No actual log available";
    const escapedComparedLog = escapeHtml(comparedLog) || "No compared log available";
    
    const logsAreIdentical = actualLog === comparedLog;
    const diffMessage = logsAreIdentical ? 
        '<div class="diff-message identical">✓ No differences found - logs are identical</div>' :
        '<div class="diff-message different">⚠ Differences found between logs (highlighted below)</div>';
    
    const {actualHighlighted, comparedHighlighted} = generateDiffHighlight(escapedActualLog, escapedComparedLog);
    
    modalBody.innerHTML = `
        <div class="log-comparison-container">
            ${diffMessage}
            <div class="log-comparison-columns" id="logComparisonColumns">
                <div class="log-column">
                    <h4>Actual Log</h4>
                    <div class="log-content" id="actualLogContent">
                        <pre>${actualHighlighted}</pre>
                    </div>
                </div>
                <div class="log-column">
                    <h4>Compared Log</h4>
                    <div class="log-content" id="comparedLogContent">
                        <pre>${comparedHighlighted}</pre>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    setTimeout(function() {
        initializeSynchronizedScrolling();
        disableBodyScroll();
    }, 100);
}

/**
 * Show action details in modal
 */
function showActionDetails(modalBody, button) {
    const action = button.getAttribute("data-action");
    
    modalBody.innerHTML = `
        <div class="detail-section">
            <h4>Action Details</h4>
            <div class="detail-item">
                <strong>Action:</strong><br>
                ${action || "No action data available"}
            </div>
        </div>
    `;
}

/**
 * Parse scenarios from content string
 */
function parseScenarios(content) {
    if (!content || content.trim() === "") {
        return ["No scenario data available"];
    }
    
    // Split by newlines first
    const lines = content.split('\n').map(s => s.trim()).filter(s => s.length > 0);
    
    if (lines.length > 0) {
        return lines;
    }
    
    // Fallback: try comma delimiter
    if (content.includes(',')) {
        return content.split(',').map(s => s.trim()).filter(s => s.length > 0);
    }
    
    return [content.trim()];
}

/**
 * Build scenario HTML
 */
function buildScenarioHtml(scenarios) {
    let html = '<div class="detail-section"><h4>Scenarios (' + scenarios.length + ')</h4>';
    
    if (scenarios.length === 1) {
        html += '<ul style="margin-top: 10px; padding-left: 20px;">' +
            '<li style="margin-bottom: 10px; font-family: monospace; background: #f9f9f9; ' +
            'padding: 10px; border-radius: 3px; word-break: break-word;">' +
            scenarios[0] + '</li></ul>';
    } else {
        html += '<ul style="margin-top: 10px; padding-left: 20px;">';
        scenarios.forEach(function(scenario) {
            html += '<li style="margin-bottom: 10px; font-family: monospace; background: #f9f9f9; ' +
                'padding: 8px; border-radius: 3px; word-break: break-word;">' +
                scenario + '</li>';
        });
        html += '</ul>';
    }
    
    html += '</div>';
    return html;
}

/**
 * Initialize test name links
 */
function initializeTestNameLinks() {
    document.addEventListener('click', function(event) {
        if (!event.target.classList.contains('test-name-link')) return;
        
        event.preventDefault();
        const testName = event.target.getAttribute('data-test-name');
        const testResultLink = event.target.getAttribute('data-test-result-link');
        
        // Track analytics
        if (window.abaAnalytics) {
            window.abaAnalytics.trackLinkClick('test_name', testName, testResultLink, {
                has_link: !!(testResultLink && testResultLink.trim() !== '')
            });
        }
        
        if (testResultLink && testResultLink.trim() !== '') {
            window.open(testResultLink, '_blank');
        } else {
            console.log('Test name clicked:', testName);
            alert('Test result link not available for: ' + testName);
        }
    });
}

/**
 * Initialize note ID links
 */
function initializeNoteIdLinks() {
    document.addEventListener('click', function(event) {
        if (!event.target.classList.contains('note-id-link')) return;
        
        event.preventDefault();
        const noteId = event.target.getAttribute('data-note-id');
        
        // Track analytics
        if (window.abaAnalytics) {
            const trackingUrl = getNoteUrl(noteId);
            window.abaAnalytics.trackLinkClick('note_id', noteId, trackingUrl, {
                is_valid: !!(noteId && noteId !== 'N/A' && noteId.trim() !== '')
            });
        }
        
        if (noteId && noteId !== 'N/A' && noteId.trim() !== '') {
            const targetUrl = getNoteUrl(noteId);
            window.open(targetUrl, '_blank');
        } else {
            console.log('Invalid note ID:', noteId);
            alert('Invalid note ID: ' + noteId);
        }
    });
}

/**
 * Get note URL based on note ID format
 */
function getNoteUrl(noteId) {
    if (noteId.includes('-')) {
        return 'https://strategyagile.atlassian.net/browse/' + noteId;
    } else {
        return 'https://rally1.rallydev.com/#/search/?keywords=' + noteId;
    }
}

/**
 * Close modal
 */
function closeModal(modal) {
    // Track analytics
    if (window.abaAnalytics) {
        window.abaAnalytics.trackModalOperation('detail_modal', 'close');
    }
    
    modal.style.display = "none";
    
    // Re-enable body scroll if it was disabled
    if (document.body.hasAttribute('data-scroll-top')) {
        enableBodyScroll();
    }
}

/**
 * Initialize go to top buttons
 */
export function initializeGoToTopButtons() {
    const goToTopBtns = document.getElementsByClassName("go-to-top-btn");
    
    for (let i = 0; i < goToTopBtns.length; i++) {
        goToTopBtns[i].addEventListener("click", function() {
            const sectionId = this.getAttribute("data-section");
            const targetSection = document.getElementById(sectionId);
            
            // Track analytics
            if (window.abaAnalytics) {
                window.abaAnalytics.trackButtonClick('go_to_top', 'Go to Top', {
                    target_section: sectionId
                });
            }
            
            if (targetSection) {
                targetSection.scrollIntoView({ 
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    }
}

