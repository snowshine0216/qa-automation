// static/others/js/activity-summary/components/summary-renderer.js
/**
 * SummaryRenderer - Renders combined GitHub + Jira results in tabbed view.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.6
 */

import { TaskStatus } from '../constants.js';

export class SummaryRenderer {
    constructor(containerId) {
        this.containerId = containerId;
        this.container = document.getElementById(containerId);
    }

    /**
     * Render combined results in tabbed view
     * @param {Object} results - {github: {...}, jira: {...}}
     */
    render(results) {
        if (!this.container) {
            console.error(`SummaryRenderer: Container ${this.containerId} not found`);
            return;
        }

        const githubData = results?.github;
        const jiraData = results?.jira;

        // Generate unique ID for tab group
        const tabId = `summary-tabs-${Date.now()}`;

        this.container.innerHTML = `
            <div class="col-12">
                <div class="card results-card">
                    <div class="card-header">
                        <ul class="nav nav-tabs card-header-tabs" id="${tabId}" role="tablist">
                            <li class="nav-item" role="presentation">
                                <button class="nav-link active" id="github-tab" data-bs-toggle="tab" 
                                        data-bs-target="#github-content" type="button" role="tab">
                                    <i class="fab fa-github me-2"></i>GitHub Summary
                                    ${this.renderStatusBadge(githubData?.status)}
                                </button>
                            </li>
                            <li class="nav-item" role="presentation">
                                <button class="nav-link" id="jira-tab" data-bs-toggle="tab" 
                                        data-bs-target="#jira-content" type="button" role="tab">
                                    <i class="fab fa-jira me-2"></i>Jira Summary
                                    ${this.renderStatusBadge(jiraData?.status)}
                                </button>
                            </li>
                        </ul>
                    </div>
                    <div class="card-body">
                        <div class="tab-content">
                            <div class="tab-pane fade show active" id="github-content" role="tabpanel">
                                ${this.renderServiceContent('github', githubData)}
                            </div>
                            <div class="tab-pane fade" id="jira-content" role="tabpanel">
                                ${this.renderServiceContent('jira', jiraData)}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Render status badge
     * @param {string} status - Task status
     * @returns {string} HTML string
     */
    renderStatusBadge(status) {
        if (!status) return '';

        const badgeClass = {
            [TaskStatus.COMPLETED]: 'bg-success',
            [TaskStatus.FAILED]: 'bg-danger',
            [TaskStatus.TIMEOUT]: 'bg-warning'
        }[status] || 'bg-secondary';

        const icon = {
            [TaskStatus.COMPLETED]: 'check-circle',
            [TaskStatus.FAILED]: 'times-circle',
            [TaskStatus.TIMEOUT]: 'clock'
        }[status] || 'question-circle';

        return `<span class="badge ${badgeClass} ms-2"><i class="fas fa-${icon}"></i></span>`;
    }

    /**
     * Render content for a service (GitHub or Jira)
     * @param {string} service - 'github' or 'jira'
     * @param {Object} data - Service result data
     * @returns {string} HTML string
     */
    renderServiceContent(service, data) {
        if (!data) {
            return this.renderEmptyState(service);
        }

        if (data.status === TaskStatus.FAILED) {
            return this.renderError(data.error || `${service} summary generation failed`);
        }

        if (data.status === TaskStatus.TIMEOUT) {
            return this.renderError(`${service} summary generation timed out`);
        }

        if (data.status === TaskStatus.COMPLETED) {
            const result = data.result;
            if (!result) {
                return this.renderEmptyState(service);
            }
            return this.renderSummaryResult(service, result);
        }

        return this.renderEmptyState(service);
    }

    /**
     * Render empty state
     * @param {string} service
     * @returns {string} HTML string
     */
    renderEmptyState(service) {
        const icon = service === 'github' ? 'fab fa-github' : 'fab fa-jira';
        return `
            <div class="text-center py-5">
                <i class="${icon} fa-3x text-muted mb-3"></i>
                <p class="text-muted">No ${service} summary data available</p>
            </div>
        `;
    }

    /**
     * Render error state
     * @param {string} errorMessage
     * @returns {string} HTML string
     */
    renderError(errorMessage) {
        return `
            <div class="alert alert-danger">
                <i class="fas fa-exclamation-triangle me-2"></i>
                ${this.escapeHtml(errorMessage)}
            </div>
        `;
    }

    /**
     * Render summary result
     * @param {string} service - 'github' or 'jira'
     * @param {Object} result - Summary result data
     * @returns {string} HTML string
     */
    renderSummaryResult(service, result) {
        const userSummaries = result.user_summaries || [];
        const aggregatedSummary = result.aggregated_summary;
        const costMetrics = result.cost_metrics;

        let html = '';

        // Aggregated summary section
        if (aggregatedSummary) {
            html += `
                <div class="aggregated-summary mb-4">
                    <h5><i class="fas fa-chart-pie me-2"></i>Aggregated Summary</h5>
                    <div class="summary-content bg-light p-3 rounded">
                        ${this.renderMarkdown(aggregatedSummary)}
                    </div>
                </div>
            `;
        }

        // User summaries in table format
        if (userSummaries.length > 0) {
            html += `
                <div class="user-summaries mb-4">
                    <h5><i class="fas fa-users me-2"></i>User Summaries (${userSummaries.length})</h5>
                    ${service === 'jira' 
                        ? this.renderJiraUserSummariesTable(userSummaries) 
                        : this.renderGitHubUserSummariesTable(userSummaries)}
                </div>
            `;
        }

        // Cost metrics - hidden from UI as per user request
        // if (costMetrics) {
        //     html += this.renderCostMetrics(service, costMetrics);
        // }

        return html || this.renderEmptyState(service);
    }

    /**
     * Get user display name from summary object.
     * Handles both Jira and GitHub response formats.
     * @param {Object} userSummary - User summary object
     * @param {string} source - 'jira' or 'github'
     * @returns {string} Display name
     */
    getUserDisplayName(userSummary, source) {
        if (source === 'jira') {
            // Jira format: { user_name: "Xue, Yin", user_email: "xuyin@example.com" }
            return userSummary.user_name || userSummary.user_email || 'Unknown User';
        } else {
            // GitHub format: { name: "Xue, Yin", github_user: "xuyin_mstr" }
            return userSummary.name || userSummary.github_user || 'Unknown User';
        }
    }

    /**
 * Render Jira user summaries in table format.
 * @param {Array} userSummaries - Array of user summary objects
 * @returns {string} HTML string
 */
renderJiraUserSummariesTable(userSummaries) {
    if (!userSummaries || userSummaries.length === 0) {
        return '<p class="text-muted">No user summaries available.</p>';
    }

    let tableHTML = `
        <div class="table-responsive">
            <table class="table table-striped table-hover user-summaries-table">
                <thead class="activity-summary-table-header">
                    <tr>
                        <th>User Name</th>
                        <th>Customer Issues<br><small>(RCA / Processed)</small></th>
                        <th>Feature Issues</th>
                        <th>Key Activities</th>
                        <th>Summary</th>
                    </tr>
                </thead>
                <tbody>
    `;

    for (const user of userSummaries) {
        const userName = this.getUserDisplayName(user, 'jira');
        const customerIssuesCell = this.formatCustomerIssuesCell(user);
        const featureIssuesCell = this.formatFeatureIssuesCell(user);
        // Render key activities as a list
        const keyActivitiesCell = this.renderKeyActivitiesList(user.key_activities);
        // Use list view summary with customer and non-customer summaries
        const summaryCell = this.renderJiraSummaryListView(user);

        tableHTML += `
                    <tr>
                        <td class="user-name-cell">
                            <strong>${this.escapeHtml(userName)}</strong>
                            <br><small class="text-muted">${this.escapeHtml(user.user_email || '')}</small>
                        </td>
                        <td class="customer-issues-cell">${customerIssuesCell}</td>
                        <td class="feature-issues-cell">${featureIssuesCell}</td>
                        <td class="key-activities-cell">${keyActivitiesCell}</td>
                        <td class="summary-cell">${summaryCell}</td>
                    </tr>
        `;
    }

    tableHTML += `
                </tbody>
            </table>
        </div>
    `;

    return tableHTML;
}

    /**
 * Render GitHub user summaries in table format.
 * @param {Array} userSummaries - Array of user summary objects
 * @returns {string} HTML string
 */
renderGitHubUserSummariesTable(userSummaries) {
    if (!userSummaries || userSummaries.length === 0) {
        return '<p class="text-muted">No user summaries available.</p>';
    }

    let tableHTML = `
        <div class="table-responsive">
            <table class="table table-striped table-hover user-summaries-table">
                <thead class="activity-summary-table-header">
                    <tr>
                        <th>User</th>
                        <th>Commits</th>
                        <th>PRs</th>
                        <th>Files Changed</th>
                        <th>Lines (Add/Del)</th>
                        <th>Key Activities</th>
                        <th>Summary</th>
                    </tr>
                </thead>
                <tbody>
    `;

    for (const user of userSummaries) {
        const userName = this.getUserDisplayName(user, 'github');
        const githubUser = user.github_user || '';
        const commits = user.commit_count || 0;
        const prs = user.pr_count || 0;
        const filesChanged = user.files_changed || 0;
        const additions = user.additions || 0;
        const deletions = user.deletions || 0;
        // Render key activities as a list
        const keyActivitiesCell = this.renderKeyActivitiesList(user.key_activities);
        // Use expandable summary
        const summary = this.renderExpandableSummary(user.summary, 200);

        tableHTML += `
                    <tr>
                        <td class="user-name-cell">
                            <strong>${this.escapeHtml(userName)}</strong>
                            <br><small class="text-muted">@${this.escapeHtml(githubUser)}</small>
                        </td>
                        <td class="text-center"><span class="badge bg-info">${commits}</span></td>
                        <td class="text-center"><span class="badge bg-success">${prs}</span></td>
                        <td class="text-center">${filesChanged}</td>
                        <td class="lines-cell">
                            <span class="text-success">+${this.formatNumber(additions)}</span>
                            <br><span class="text-danger">-${this.formatNumber(deletions)}</span>
                        </td>
                        <td class="key-activities-cell">${keyActivitiesCell}</td>
                        <td class="summary-cell">${summary}</td>
                    </tr>
        `;
    }

    tableHTML += `
                </tbody>
            </table>
        </div>
    `;

    return tableHTML;
}

/**
 * Render key activities as a bullet list.
 * @param {Array} keyActivities - Array of key activity strings
 * @returns {string} HTML string with list
 */
renderKeyActivitiesList(keyActivities) {
    if (!keyActivities || keyActivities.length === 0) {
        return '<span class="text-muted">No activities recorded</span>';
    }

    const maxVisible = 3;
    const hasMore = keyActivities.length > maxVisible;
    const visibleActivities = keyActivities.slice(0, maxVisible);
    const uniqueId = `activities-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;

    let html = '<ul class="key-activities-list">';
    
    for (const activity of visibleActivities) {
        html += `<li>${this.escapeHtml(activity)}</li>`;
    }
    
    if (hasMore) {
        const remainingCount = keyActivities.length - maxVisible;
        html += `
            <li class="activities-expand-container" id="${uniqueId}-collapsed">
                <a href="#" class="expand-activities-btn" onclick="document.getElementById('${uniqueId}-collapsed').style.display='none'; document.getElementById('${uniqueId}-expanded').style.display='block'; return false;">
                    <i class="fas fa-chevron-down"></i> Show ${remainingCount} more...
                </a>
            </li>
        `;
        
        // Hidden expanded list
        html += `<div id="${uniqueId}-expanded" style="display: none;">`;
        for (let i = maxVisible; i < keyActivities.length; i++) {
            html += `<li>${this.escapeHtml(keyActivities[i])}</li>`;
        }
        html += `
            <li class="activities-collapse-container">
                <a href="#" class="collapse-activities-btn" onclick="document.getElementById('${uniqueId}-collapsed').style.display='block'; document.getElementById('${uniqueId}-expanded').style.display='none'; return false;">
                    <i class="fas fa-chevron-up"></i> Show less
                </a>
            </li>
        </div>`;
    }
    
    html += '</ul>';
    return html;
}

    /**
     * Format customer issues cell with counts and breakdown.
     * Format: "11 (RCA: 4 / Processed: 7)"
     * @param {Object} user - User summary object
     * @returns {string} HTML string
     */
    formatCustomerIssuesCell(user) {
        const total = user.customer_count || 0;
        const rca = user.rca_customer_count || 0;
        const processed = user.processed_customer_count || 0;

        return `
            <span class="badge bg-primary">${total}</span>
            <br><small class="text-muted">RCA: ${rca} / Processed: ${processed}</small>
        `;
    }

    /**
     * Format feature issues cell with badge (matching customer issues style).
     * @param {Object} user - User summary object
     * @returns {string} HTML string
     */
    formatFeatureIssuesCell(user) {
        const total = user.non_customer_count || 0;
        return `<span class="badge bg-secondary">${total}</span>`;
    }

    /**
     * Render Jira summary as a list view showing customer and non-customer summaries.
     * @param {Object} user - User summary object
     * @returns {string} HTML string with list view of summaries
     */
    renderJiraSummaryListView(user) {
        let html = '<ul class="summary-list-view">';
        
        // Customer Defects Summary
        if (user.customer_summary) {
            html += `
                <li>
                    <strong class="summary-label customer-label"><i class="fas fa-user-tie me-1"></i>Customer Defects:</strong>
                    ${this.renderExpandableSummary(user.customer_summary, 150)}
                </li>
            `;
        } else {
            html += `
                <li>
                    <strong class="summary-label customer-label"><i class="fas fa-user-tie me-1"></i>Customer Defects:</strong>
                    <span class="text-muted">No customer defect activity</span>
                </li>
            `;
        }
        
        // Internal Defects Summary (non_customer_summary)
        if (user.non_customer_summary) {
            html += `
                <li>
                    <strong class="summary-label internal-label"><i class="fas fa-tools me-1"></i>Internal Defects:</strong>
                    ${this.renderExpandableSummary(user.non_customer_summary, 150)}
                </li>
            `;
        } else {
            html += `
                <li>
                    <strong class="summary-label internal-label"><i class="fas fa-tools me-1"></i>Internal Defects:</strong>
                    <span class="text-muted">No internal defect activity</span>
                </li>
            `;
        }
        
        html += '</ul>';
        return html;
    }

    /**
     * Truncate summary text with ellipsis.
     * @param {string} text - Text to truncate
     * @param {number} maxLength - Maximum length
     * @returns {string} Truncated text
     */
    truncateSummary(text, maxLength) {
        if (!text) return '';
        if (text.length <= maxLength) return text;
        return text.substring(0, maxLength) + '...';
    }

    /**
     * Render expandable summary cell with toggle functionality.
     * @param {string} text - Full summary text
     * @param {number} maxLength - Maximum length before truncating
     * @param {string} cellClass - CSS class for the cell
     * @returns {string} HTML string with expandable content
     */
    renderExpandableSummary(text, maxLength, cellClass = '') {
        if (!text) return '<span class="text-muted">N/A</span>';
        
        const escapedText = this.escapeHtml(text);
        
        // If text is short, just return it directly
        if (text.length <= maxLength) {
            return escapedText;
        }
        
        // Generate unique ID for this expandable section
        const uniqueId = `summary-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
        const truncatedText = this.escapeHtml(text.substring(0, maxLength));
        
        return `
            <div class="expandable-summary ${cellClass}">
                <div class="summary-truncated" id="${uniqueId}-truncated">
                    ${truncatedText}...
                    <button type="button" class="btn btn-link btn-sm p-0 ms-1 expand-summary-btn" 
                            onclick="document.getElementById('${uniqueId}-truncated').style.display='none'; document.getElementById('${uniqueId}-full').style.display='block';">
                        <i class="fas fa-chevron-down"></i> Show more
                    </button>
                </div>
                <div class="summary-full" id="${uniqueId}-full" style="display: none;">
                    ${escapedText}
                    <button type="button" class="btn btn-link btn-sm p-0 ms-1 collapse-summary-btn" 
                            onclick="document.getElementById('${uniqueId}-full').style.display='none'; document.getElementById('${uniqueId}-truncated').style.display='block';">
                        <i class="fas fa-chevron-up"></i> Show less
                    </button>
                </div>
            </div>
        `;
    }

    /**
     * Format large numbers with thousands separator.
     * @param {number} num - Number to format
     * @returns {string} Formatted number
     */
    formatNumber(num) {
        return num.toLocaleString();
    }

    /**
     * Render cost metrics section
     * @param {string} service
     * @param {Object} costMetrics
     * @returns {string} HTML string
     */
    renderCostMetrics(service, costMetrics) {
        const totalCost = costMetrics.total_cost || 0;
        const inputTokens = costMetrics.total_input_tokens || 0;
        const outputTokens = costMetrics.total_output_tokens || 0;

        return `
            <div class="cost-metrics">
                <h6><i class="fas fa-coins me-2"></i>Cost Metrics</h6>
                <div class="row text-center">
                    <div class="col-4">
                        <div class="metric-card p-2 bg-light rounded">
                            <div class="metric-value fw-bold">$${totalCost.toFixed(4)}</div>
                            <div class="metric-label text-muted small">Total Cost</div>
                        </div>
                    </div>
                    <div class="col-4">
                        <div class="metric-card p-2 bg-light rounded">
                            <div class="metric-value fw-bold">${inputTokens.toLocaleString()}</div>
                            <div class="metric-label text-muted small">Input Tokens</div>
                        </div>
                    </div>
                    <div class="col-4">
                        <div class="metric-card p-2 bg-light rounded">
                            <div class="metric-value fw-bold">${outputTokens.toLocaleString()}</div>
                            <div class="metric-label text-muted small">Output Tokens</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Render markdown content as HTML
     * Simple markdown to HTML conversion for basic formatting
     * @param {string} markdown
     * @returns {string} HTML string
     */
    renderMarkdown(markdown) {
        if (!markdown) return '';

        let html = this.escapeHtml(markdown);

        // Convert markdown to HTML (basic support)
        html = html
            // Headers
            .replace(/^### (.+)$/gm, '<h5>$1</h5>')
            .replace(/^## (.+)$/gm, '<h4>$1</h4>')
            .replace(/^# (.+)$/gm, '<h3>$1</h3>')
            // Bold
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            // Italic
            .replace(/\*(.+?)\*/g, '<em>$1</em>')
            // Code inline
            .replace(/`(.+?)`/g, '<code>$1</code>')
            // Lists
            .replace(/^- (.+)$/gm, '<li>$1</li>')
            .replace(/^(\d+)\. (.+)$/gm, '<li>$2</li>')
            // Line breaks
            .replace(/\n/g, '<br>');

        // Wrap consecutive <li> in <ul>
        html = html.replace(/(<li>.*?<\/li>)+/gs, '<ul>$&</ul>');

        return html;
    }

    /**
     * Clear the container
     */
    clear() {
        if (this.container) {
            this.container.innerHTML = '';
        }
    }

    /**
     * Escape HTML for safe display
     * @param {string} text
     * @returns {string}
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = String(text);
        return div.innerHTML;
    }
}

export default SummaryRenderer;
