/**
 * AWS Operations Main Entry Point
 * Handles UI interactions with Celery HTTP polling for progress tracking
 */

import { CONFIG } from './config.js';
import AWSApiClient from './services/aws-api-client.js';
import { AWSTaskMonitor } from './components/aws-task-monitor.js';
import { showToast } from './utils/toast.js';

/**
 * Console Logger for AWS Operations
 * Logs messages to the Console panel UI
 */
class ConsoleLogger {
    constructor(elementId) {
        this.consoleElement = document.getElementById(elementId);
        this.maxEntries = 100;
    }

    log(message, type = 'info') {
        if (!this.consoleElement) return;

        const entry = document.createElement('div');
        entry.className = `console-entry console-${type}`;
        
        const timestamp = new Date().toLocaleTimeString();
        entry.innerHTML = `
            <span class="console-timestamp">[${timestamp}]</span>
            <span class="console-message">${this.escapeHtml(message)}</span>
        `;

        this.consoleElement.appendChild(entry);
        this.consoleElement.scrollTop = this.consoleElement.scrollHeight;
        this.limitEntries();
    }

    success(message) { this.log(message, 'success'); }
    error(message) { this.log(message, 'error'); }
    warning(message) { this.log(message, 'warning'); }
    info(message) { this.log(message, 'info'); }

    clear() {
        if (this.consoleElement) {
            this.consoleElement.innerHTML = '';
        }
    }

    limitEntries() {
        if (!this.consoleElement) return;
        const entries = this.consoleElement.querySelectorAll('.console-entry');
        if (entries.length > this.maxEntries) {
            const toRemove = entries.length - this.maxEntries;
            for (let i = 0; i < toRemove; i++) {
                entries[i].remove();
            }
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

/**
 * AWS Operations Manager
 * Handles all AWS operations with Celery HTTP polling
 */
class AWSOperationsManager {
    constructor() {
        this.console = new ConsoleLogger('consoleOutput');
        this.currentTaskId = null;
        this.currentMonitor = null;
        this.currentActiveButton = null;
        
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.updateConnectionStatus('ready');
        this.console.info('AWS Operations Manager initialized');
        this.console.info('Ready to execute operations');
    }

    setupEventListeners() {
        // Update Hosts Button
        const updateHostsBtn = document.getElementById('updateHostsBtn');
        if (updateHostsBtn) {
            updateHostsBtn.addEventListener('click', () => this.executeUpdateHosts(updateHostsBtn));
        }

        // Library Upgrade Buttons
        const libraryBranchBtn = document.getElementById('libraryBranchBtn');
        if (libraryBranchBtn) {
            libraryBranchBtn.addEventListener('click', () => this.executeLibraryUpgrade('branch', libraryBranchBtn));
        }

        const libraryUrlBtn = document.getElementById('libraryUrlBtn');
        if (libraryUrlBtn) {
            libraryUrlBtn.addEventListener('click', () => this.executeLibraryUpgrade('url', libraryUrlBtn));
        }

        // Collaboration Upgrade Buttons
        const collaborationBranchBtn = document.getElementById('collaborationBranchBtn');
        if (collaborationBranchBtn) {
            collaborationBranchBtn.addEventListener('click', () => this.executeCollaborationUpgrade('branch', collaborationBranchBtn));
        }

        const collaborationUrlBtn = document.getElementById('collaborationUrlBtn');
        if (collaborationUrlBtn) {
            collaborationUrlBtn.addEventListener('click', () => this.executeCollaborationUpgrade('url', collaborationUrlBtn));
        }

        // Clear Console Button
        const clearConsoleBtn = document.getElementById('clearConsole');
        if (clearConsoleBtn) {
            clearConsoleBtn.addEventListener('click', () => {
                this.console.clear();
                this.console.info('Console cleared');
            });
        }

        // Enter key handling for inputs
        document.querySelectorAll('input').forEach(input => {
            input.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                }
            });
        });
    }

    getConnectionConfig() {
        const envId = document.getElementById('envId')?.value?.trim();
        const username = document.getElementById('username')?.value?.trim() || 'mstr';
        const password = document.getElementById('password')?.value?.trim();
        const apiKey = document.getElementById('restApiKey')?.value?.trim() || '';

        return {
            env_id: envId,
            username: username,
            password: password,
            api_key: apiKey
        };
    }

    validateConnection() {
        const config = this.getConnectionConfig();
        if (!config.env_id) {
            showToast('Please enter Environment ID', 'warning');
            this.console.warning('Validation failed: Environment ID is required');
            return null;
        }
        if (!config.password) {
            showToast('Please enter Password', 'warning');
            this.console.warning('Validation failed: Password is required');
            return null;
        }
        return config;
    }

    async executeUpdateHosts(button) {
        const config = this.validateConnection();
        if (!config) return;

        this.setButtonLoading(button, true);
        this.console.info(`Starting hosts update for env-${config.env_id}...`);
        this.updateConnectionStatus('running');

        try {
            const response = await AWSApiClient.updateHosts(config);
            this.console.success(`Task started: ${response.task_id}`);
            this.monitorTask(response.task_id, button, 'Update Hosts');
        } catch (error) {
            this.handleError(error, button, 'Update Hosts');
        }
    }

    async executeLibraryUpgrade(type, button) {
        const config = this.validateConnection();
        if (!config) return;

        if (type === 'branch') {
            const branch = document.getElementById('libraryBranch')?.value?.trim();
            if (!branch) {
                showToast('Please enter branch name', 'warning');
                this.console.warning('Validation failed: Branch name is required');
                return;
            }
            config.branch = branch;
        } else {
            const url = document.getElementById('libraryUrl')?.value?.trim();
            if (!url) {
                showToast('Please enter download URL', 'warning');
                this.console.warning('Validation failed: Download URL is required');
                return;
            }
            config.download_link = url;
        }

        this.setButtonLoading(button, true);
        this.console.info(`Starting library upgrade for env-${config.env_id}...`);
        this.updateConnectionStatus('running');

        try {
            const response = await AWSApiClient.upgradeLibrary(config);
            this.console.success(`Task started: ${response.task_id}`);
            this.monitorTask(response.task_id, button, 'Library Upgrade');
        } catch (error) {
            this.handleError(error, button, 'Library Upgrade');
        }
    }

    async executeCollaborationUpgrade(type, button) {
        const config = this.validateConnection();
        if (!config) return;

        if (type === 'branch') {
            const branch = document.getElementById('collaborationBranch')?.value?.trim();
            if (!branch) {
                showToast('Please enter branch name', 'warning');
                this.console.warning('Validation failed: Branch name is required');
                return;
            }
            config.branch = branch;
        } else {
            const url = document.getElementById('collaborationUrl')?.value?.trim();
            if (!url) {
                showToast('Please enter download URL', 'warning');
                this.console.warning('Validation failed: Download URL is required');
                return;
            }
            config.download_link = url;
        }

        this.setButtonLoading(button, true);
        this.console.info(`Starting collaboration upgrade for env-${config.env_id}...`);
        this.updateConnectionStatus('running');

        try {
            const response = await AWSApiClient.upgradeCollaboration(config);
            this.console.success(`Task started: ${response.task_id}`);
            this.monitorTask(response.task_id, button, 'Collaboration Upgrade');
        } catch (error) {
            this.handleError(error, button, 'Collaboration Upgrade');
        }
    }

    monitorTask(taskId, button, operationName) {
        // Stop existing monitor if any
        if (this.currentMonitor) {
            this.currentMonitor.stop();
        }

        this.currentTaskId = taskId;
        this.currentActiveButton = button;

        // Create new monitor with HTTP polling
        this.currentMonitor = new AWSTaskMonitor(taskId);

        this.currentMonitor
            .onProgress((data) => {
                this.console.info(`[${taskId.slice(0, 8)}] ${data.message || 'Processing...'}`);
                this.updateProgress(data.progress || 0);
            })
            .onComplete((data) => {
                this.console.success(`[${taskId.slice(0, 8)}] ✓ ${operationName} completed successfully`);
                this.updateProgress(100);
                this.updateConnectionStatus('ready');
                showToast(`${operationName} completed successfully`, 'success');
                this.setButtonLoading(button, false);
                this.currentMonitor = null;
                this.currentActiveButton = null;
            })
            .onError((data) => {
                this.console.error(`[${taskId.slice(0, 8)}] ✗ ${operationName} failed: ${data.message || 'Unknown error'}`);
                this.updateProgress(0);
                this.updateConnectionStatus('error');
                showToast(`${operationName} failed: ${data.message || 'Unknown error'}`, 'error');
                this.setButtonLoading(button, false);
                this.currentMonitor = null;
                this.currentActiveButton = null;
            });

        // Start HTTP polling
        this.currentMonitor.start();
    }

    handleError(error, button, operationName) {
        const errorMessage = error.responseData?.error || error.message || 'Unknown error';
        this.console.error(`${operationName} failed: ${errorMessage}`);
        showToast(`${operationName} failed: ${errorMessage}`, 'error');
        this.setButtonLoading(button, false);
        this.updateConnectionStatus('error');
    }

    updateConnectionStatus(status) {
        const statusBadge = document.getElementById('connectionStatus');
        if (!statusBadge) return;

        const statusConfig = {
            'ready': { class: 'bg-primary', text: 'Ready' },
            'running': { class: 'bg-warning text-dark', text: 'Running' },
            'error': { class: 'bg-danger', text: 'Error' },
            'success': { class: 'bg-success', text: 'Success' }
        };

        const config = statusConfig[status] || statusConfig['ready'];
        statusBadge.className = `badge ${config.class}`;
        statusBadge.textContent = config.text;
    }

    updateProgress(progress) {
        const progressBar = document.getElementById('progressBar');
        const progressText = document.getElementById('progressText');
        
        if (progressBar) {
            progressBar.style.width = `${progress}%`;
            
            if (progress > 0 && progress < 100) {
                progressBar.classList.add('progress-bar-animated', 'progress-bar-striped');
            } else {
                progressBar.classList.remove('progress-bar-animated', 'progress-bar-striped');
            }
        }

        if (progressText) {
            progressText.textContent = progress === 0 ? 'Ready' : `${progress}%`;
        }
    }

    setButtonLoading(button, isLoading) {
        if (!button) return;
        
        const originalText = button.getAttribute('data-original-text') || button.innerHTML;
        
        if (isLoading) {
            if (!button.getAttribute('data-original-text')) {
                button.setAttribute('data-original-text', button.innerHTML);
            }
            button.disabled = true;
            button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Working...';
        } else {
            button.disabled = false;
            button.innerHTML = originalText;
            button.removeAttribute('data-original-text');
        }
    }
}

// Initialize when DOM is loaded
function initializeAWSManager() {
    // Only initialize if on AWS page (check for envId field)
    if (document.getElementById('envId')) {
        window.awsManager = new AWSOperationsManager();
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeAWSManager);
} else {
    initializeAWSManager();
}

// Export for external use
export {
    CONFIG,
    AWSTaskMonitor,
    AWSApiClient,
    showToast,
    AWSOperationsManager
};
