# AWS Service - Frontend Celery Integration

**Status**: Planned  
**Priority**: High  
**Related**: [Backend Celery Refactoring](./BACKEND_CELERY_REFACTORING.md), [Development Workflow](../../../../.cursor/rules/development-workflow.mdc)

## Overview

This document describes the frontend implementation required to support asynchronous AWS operations using Celery tasks. The design uses **HTTP polling only** for progress tracking, following the pattern established by the Visual Diff Service.

For backend implementation details, see [BACKEND_CELERY_REFACTORING.md](./BACKEND_CELERY_REFACTORING.md).

---

## Architecture Overview

### HTTP Polling Progress Tracking

The frontend uses HTTP polling to track task progress:

**HTTP Polling** - REST API status checks
- Reliable progress tracking
- Simple implementation, no WebSocket complexity
- Task state persists in Redis via Celery
- Survives page refreshes and network interruptions
- Configurable polling interval (default 2 seconds)

### Component Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     User Interface                       │
│                  (aws-operation-form.js)                 │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│                  Task Monitor                            │
│              (aws-task-monitor.js)                       │
│              Uses HTTP Polling Only                      │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│                    API Client                            │
│                (aws-api-client.js)                       │
│             Handles HTTP polling                         │
└─────────────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│              Django Backend (Celery)                     │
│    POST /api/aws/update-hosts/                          │
│    POST /api/aws/upgrade-library/                       │
│    POST /api/aws/upgrade-collaboration/                 │
│    GET  /api/aws/task-status/<task_id>/                 │
└─────────────────────────────────────────────────────────┘
```

---

## File Structure

### New Files (HTTP Polling)

```
static/aws_helper/
├── js/
│   ├── config.js                  # Centralized configuration
│   ├── services/
│   │   └── aws-api-client.js      # HTTP API integration with polling
│   ├── components/
│   │   ├── aws-task-monitor.js    # HTTP polling progress tracker
│   │   └── aws-operation-form.js  # Form handler
├── css/
│   └── aws-operations.css         # Progress UI styles
└── index.html                     # Main UI template

templates/
└── aws_operations.html            # Django template
```

### Files to Remove (WebSocket - DEPRECATED)

```
qm_app/views/aws_views/
└── consumers.py                   # REMOVE - WebSocket consumers (deprecated)

qm_app/
└── routing.py                     # REMOVE - WebSocket URL routing (if AWS-specific)
                                   # OR UPDATE - Remove AWS WebSocket routes
```

---

## Implementation Details

### 1. Configuration (`config.js`)

Centralize all API endpoints and configuration following frontend conventions:

```javascript
/**
 * AWS Service Configuration
 * Centralizes API endpoints, polling settings, and task limits
 */

export const CONFIG = {
  api: {
    baseUrl: '/api/aws/',
    endpoints: {
      updateHosts: 'update-hosts/',
      upgradeLibrary: 'upgrade-library/',
      upgradeCollaboration: 'upgrade-collaboration/',
      taskStatus: 'task-status/'
    }
  },
  polling: {
    interval: 2000,           // 2 seconds
    maxAttempts: 900,         // 30 minutes max (900 * 2s)
    retryDelay: 1000          // 1 second retry delay on error
  },
  taskLimits: {
    timeout: 1800000,         // 30 minutes in milliseconds
    maxRetries: 3
  }
};
```

---

### 2. API Client (`aws-api-client.js`)

Handles HTTP requests to Django Celery task endpoints with built-in polling support:

```javascript
/**
 * AWS API Client - Celery task integration with HTTP polling
 * Handles task initiation and status polling
 */

import { ApiClient } from '/static/js/utils/api-client.js';
import { Logger } from '/static/js/utils/logger.js';
import { CONFIG } from '../config.js';

const logger = new Logger('AWSApiClient');

class AWSApiClient extends ApiClient {
    constructor() {
        super(CONFIG.api.baseUrl);
        this.endpoints = CONFIG.api.endpoints;
        this.pollInterval = CONFIG.polling.interval;
        this.maxPollAttempts = CONFIG.polling.maxAttempts;
    }

    /**
     * Start update hosts operation
     * @param {Object} data - Request payload
     * @param {string} data.env_id - AWS environment ID
     * @param {string} data.username - SSH username
     * @param {string} data.password - SSH password
     * @param {string} [data.api_key] - Optional AWS API key
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async updateHosts(data) {
        logger.info('Starting update hosts operation', { env_id: data.env_id });
        return this.post(this.endpoints.updateHosts, data);
    }

    /**
     * Start library upgrade operation
     * @param {Object} data - Request payload
     * @param {string} data.env_id - AWS environment ID
     * @param {string} data.username - SSH username
     * @param {string} data.password - SSH password
     * @param {string} [data.api_key] - Optional AWS API key
     * @param {string} [data.branch] - Branch name (default: m2021)
     * @param {string} [data.download_link] - Direct download link (overrides branch)
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async upgradeLibrary(data) {
        logger.info('Starting library upgrade', { env_id: data.env_id, branch: data.branch });
        return this.post(this.endpoints.upgradeLibrary, data);
    }

    /**
     * Start collaboration upgrade operation
     * @param {Object} data - Request payload
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async upgradeCollaboration(data) {
        logger.info('Starting collaboration upgrade', { env_id: data.env_id, branch: data.branch });
        return this.post(this.endpoints.upgradeCollaboration, data);
    }

    /**
     * Get task status via HTTP
     * @param {string} taskId - Celery task ID
     * @returns {Promise<{state: string, progress: number, message: string, result?: object}>}
     */
    async getTaskStatus(taskId) {
        return this.get(`${this.endpoints.taskStatus}${taskId}/`);
    }

    /**
     * Poll task until completion
     * @param {string} taskId - Celery task ID
     * @param {Object} callbacks - Callback functions
     * @param {Function} callbacks.onProgress - Progress callback
     * @param {Function} callbacks.onComplete - Completion callback
     * @param {Function} callbacks.onError - Error callback
     * @returns {Object} - Polling controller with stop() method
     */
    pollTask(taskId, { onProgress, onComplete, onError } = {}) {
        let attempts = 0;
        let stopped = false;
        let timerId = null;

        const poll = async () => {
            if (stopped) return;

            if (attempts >= this.maxPollAttempts) {
                const errorMsg = 'Max poll attempts reached (30 minutes)';
                logger.error(errorMsg, { taskId, attempts });
                onError?.({ message: errorMsg, error: 'timeout' });
                return;
            }

            attempts++;

            try {
                const status = await this.getTaskStatus(taskId);

                switch (status.state) {
                    case 'PROGRESS':
                        onProgress?.(status);
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                        break;

                    case 'SUCCESS':
                        logger.info('Task completed successfully', { taskId });
                        onComplete?.(status);
                        break;

                    case 'FAILURE':
                        logger.error('Task failed', { taskId, status });
                        onError?.(status);
                        break;

                    case 'PENDING':
                        onProgress?.({ progress: 0, message: 'Task queued...', status: 'pending' });
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                        break;

                    default:
                        logger.warn('Unknown task state', { state: status.state, taskId });
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                }
            } catch (error) {
                logger.error('Polling error, will retry', { error, taskId, attempt: attempts });
                // Continue polling on temporary errors with retry delay
                if (!stopped && attempts < CONFIG.polling.maxRetries) {
                    timerId = setTimeout(poll, CONFIG.polling.retryDelay);
                } else if (!stopped) {
                    timerId = setTimeout(poll, this.pollInterval);
                }
            }
        };

        // Start polling
        poll();

        // Return controller
        return {
            stop: () => {
                stopped = true;
                if (timerId) {
                    clearTimeout(timerId);
                    timerId = null;
                }
                logger.info('Polling stopped', { taskId, attempts });
            }
        };
    }
}

export default new AWSApiClient();
```

**Key Features:**
- **All endpoints centralized in `config.js`** following frontend conventions
- Extends shared `ApiClient` utility for consistent error handling
- Built-in polling with configurable interval from CONFIG
- Maximum duration protection from CONFIG
- Automatic retry with configurable delay from CONFIG
- Controllable polling (can be stopped)
- Type-safe JSDoc annotations
- Centralized logging

---

### 3. Task Monitor Component (`aws-task-monitor.js`)

Simplified wrapper around HTTP polling for consistent interface:

```javascript
/**
 * AWS Task Monitor
 * Manages HTTP polling progress tracking for AWS operations
 * 
 * NOTE: This implementation uses HTTP polling only (no WebSocket).
 * The backend stores task state in Redis via Celery, which is retrieved
 * via the /api/aws/task-status/<task_id>/ endpoint.
 */

import AWSApiClient from '../services/aws-api-client.js';
import { Logger } from '/static/js/utils/logger.js';

const logger = new Logger('AWSTaskMonitor');

export class AWSTaskMonitor {
    /**
     * Create a new task monitor
     * @param {string} taskId - Celery task ID to monitor
     */
    constructor(taskId) {
        this.taskId = taskId;
        this.pollingController = null;
        this.progressCallback = null;
        this.completeCallback = null;
        this.errorCallback = null;
    }

    /**
     * Start monitoring the task via HTTP polling
     */
    start() {
        logger.info('Starting task monitoring via HTTP polling', { taskId: this.taskId });

        this.pollingController = AWSApiClient.pollTask(this.taskId, {
            onProgress: (data) => {
                logger.debug('Progress update', data);
                if (this.progressCallback) {
                    this.progressCallback(data);
                }
            },
            onComplete: (data) => {
                logger.info('Task completed', data);
                if (this.completeCallback) {
                    this.completeCallback(data);
                }
            },
            onError: (data) => {
                logger.error('Task error', data);
                if (this.errorCallback) {
                    this.errorCallback(data);
                }
            }
        });
    }

    /**
     * Register progress callback
     * @param {Function} callback - Called on progress updates
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onProgress(callback) {
        this.progressCallback = callback;
        return this;
    }

    /**
     * Register completion callback
     * @param {Function} callback - Called on task completion
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onComplete(callback) {
        this.completeCallback = callback;
        return this;
    }

    /**
     * Register error callback
     * @param {Function} callback - Called on errors
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onError(callback) {
        this.errorCallback = callback;
        return this;
    }

    /**
     * Stop monitoring
     */
    stop() {
        logger.info('Stopping task monitoring', { taskId: this.taskId });
        if (this.pollingController) {
            this.pollingController.stop();
            this.pollingController = null;
        }
    }
}
```

**Key Features:**
- Simple HTTP polling wrapper (no WebSocket complexity)
- Fluent API for callback registration (method chaining)
- Automatic cleanup via stop() method
- Delegates to AWSApiClient for actual polling logic

---

### 4. Operation Form Handler (`aws-operation-form.js`)

Form submission and task monitoring integration:

```javascript
/**
 * AWS Operation Form Handler
 * Handles form submission and task monitoring for AWS operations
 */

import AWSApiClient from '../services/aws-api-client.js';
import { AWSTaskMonitor } from '../components/aws-task-monitor.js';
import { Logger } from '/static/js/utils/logger.js';
import { showNotification } from '/static/js/utils/notification.js';

const logger = new Logger('AWSOperationForm');

export class AWSOperationForm {
    constructor(formElement, operation) {
        this.form = formElement;
        this.operation = operation; // 'update-hosts', 'upgrade-library', 'upgrade-collaboration'
        this.submitBtn = this.form.querySelector('[type="submit"]');
        this.progressContainer = document.getElementById('aws-progress-container');
        this.progressBar = document.getElementById('aws-progress-bar');
        this.progressText = document.getElementById('aws-progress-text');
        this.currentMonitor = null;

        this._attachEventListeners();
    }

    /**
     * Attach form event listeners
     * @private
     */
    _attachEventListeners() {
        this.form.addEventListener('submit', (e) => {
            e.preventDefault();
            this._handleSubmit();
        });
    }

    /**
     * Handle form submission
     * @private
     */
    async _handleSubmit() {
        logger.info('Form submitted', { operation: this.operation });

        // Validate form
        if (!this.form.checkValidity()) {
            this.form.reportValidity();
            return;
        }

        // Collect form data
        const formData = new FormData(this.form);
        const data = Object.fromEntries(formData.entries());

        // Disable form during submission
        this._setFormState(false);
        this._showProgress(0, 'Submitting request...');

        try {
            // Start Celery task based on operation
            const response = await this._startTask(data);
            logger.info('Task started', { task_id: response.task_id });

            // Monitor task progress via HTTP polling
            this._monitorTask(response.task_id);

        } catch (error) {
            logger.error('Failed to start task', { error });
            showNotification('error', 'Failed to start operation: ' + error.message);
            this._setFormState(true);
            this._hideProgress();
        }
    }

    /**
     * Start Celery task based on operation type
     * @private
     */
    async _startTask(data) {
        switch (this.operation) {
            case 'update-hosts':
                return await AWSApiClient.updateHosts(data);
            case 'upgrade-library':
                return await AWSApiClient.upgradeLibrary(data);
            case 'upgrade-collaboration':
                return await AWSApiClient.upgradeCollaboration(data);
            default:
                throw new Error(`Unknown operation: ${this.operation}`);
        }
    }

    /**
     * Monitor task progress via HTTP polling
     * @private
     */
    _monitorTask(taskId) {
        // Stop existing monitor if any
        if (this.currentMonitor) {
            this.currentMonitor.stop();
        }

        // Create new monitor (uses HTTP polling only)
        this.currentMonitor = new AWSTaskMonitor(taskId);

        this.currentMonitor
            .onProgress((data) => {
                this._showProgress(data.progress || 0, data.message);
            })
            .onComplete((data) => {
                this._showProgress(100, data.message || 'Operation completed successfully');
                showNotification('success', data.message || 'Operation completed');
                this._setFormState(true);
                setTimeout(() => this._hideProgress(), 3000);
            })
            .onError((data) => {
                this._showProgress(0, data.message || 'Operation failed');
                showNotification('error', data.message || 'Operation failed');
                this._setFormState(true);
                setTimeout(() => this._hideProgress(), 5000);
            });

        // Start HTTP polling
        this.currentMonitor.start();
    }

    /**
     * Show progress UI
     * @private
     */
    _showProgress(progress, message) {
        this.progressContainer.style.display = 'block';
        this.progressBar.style.width = `${progress}%`;
        this.progressBar.setAttribute('aria-valuenow', progress);
        this.progressText.textContent = message;
    }

    /**
     * Hide progress UI
     * @private
     */
    _hideProgress() {
        this.progressContainer.style.display = 'none';
        this.progressBar.style.width = '0%';
        this.progressText.textContent = '';
    }

    /**
     * Enable/disable form
     * @private
     */
    _setFormState(enabled) {
        this.submitBtn.disabled = !enabled;
        this.form.querySelectorAll('input, select, textarea').forEach(el => {
            el.disabled = !enabled;
        });
    }
}

// Initialize forms on page load
document.addEventListener('DOMContentLoaded', () => {
    const forms = document.querySelectorAll('[data-aws-operation]');
    forms.forEach(form => {
        const operation = form.dataset.awsOperation;
        new AWSOperationForm(form, operation);
    });
});
```

**Key Features:**
- Automatic form initialization via data attributes
- Progressive enhancement (works with basic HTML forms)
- Accessible form validation
- Progress persistence across operations

---

### 5. CSS Styles (`aws-operations.css`)

```css
/* AWS Operations Progress UI */
.progress-container {
    margin: 20px 0;
    padding: 20px;
    background: #f8f9fa;
    border-radius: 8px;
    border: 1px solid #dee2e6;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.progress {
    height: 30px;
    border-radius: 5px;
    background-color: #e9ecef;
    overflow: hidden;
}

.progress-bar {
    font-size: 14px;
    line-height: 30px;
    font-weight: 500;
    transition: width 0.3s ease;
}

.progress-text {
    font-size: 14px;
    color: #495057;
    margin: 0;
    text-align: center;
    font-weight: 500;
}

/* Task status indicators */
.task-status-pending {
    color: #6c757d;
}

.task-status-running {
    color: #0d6efd;
}

.task-status-success {
    color: #198754;
}

.task-status-error {
    color: #dc3545;
}

/* Form styling */
form[data-aws-operation] {
    padding: 20px;
    background: #ffffff;
    border-radius: 8px;
    border: 1px solid #dee2e6;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

form[data-aws-operation] .btn {
    min-width: 200px;
}

/* Disabled state during task execution */
form[data-aws-operation] :disabled {
    cursor: not-allowed;
    opacity: 0.6;
}

/* Tab styling */
.nav-tabs {
    border-bottom: 2px solid #dee2e6;
}

.nav-tabs .nav-link {
    font-weight: 500;
    color: #6c757d;
    border: none;
    border-bottom: 3px solid transparent;
    transition: all 0.2s ease;
}

.nav-tabs .nav-link:hover {
    color: #0d6efd;
    border-bottom-color: #0d6efd;
}

.nav-tabs .nav-link.active {
    color: #0d6efd;
    border-bottom-color: #0d6efd;
    background-color: transparent;
}

/* Responsive adjustments */
@media (max-width: 768px) {
    form[data-aws-operation] .btn {
        min-width: 100%;
    }
}
```

---

### 6. HTML Template (`templates/aws_operations.html`)

Django template with Bootstrap 5 UI:

```django
{# templates/aws_operations.html #}
{% extends 'base.html' %}
{% load static %}
{% load webpack_tags %}

{% block title %}AWS Operations{% endblock %}

{% block extra_css %}
    {% webpack_css 'aws_operations' %}
{% endblock %}

{% block content %}
<div class="container-fluid mt-4">
    <div class="row">
        <div class="col-12">
            <h1>AWS Environment Management</h1>

            {# Progress Container - Shared across all operations #}
            <div id="aws-progress-container" class="progress-container" style="display: none;">
                <div class="progress">
                    <div id="aws-progress-bar" 
                         class="progress-bar progress-bar-striped progress-bar-animated"
                         role="progressbar" 
                         aria-valuenow="0" 
                         aria-valuemin="0" 
                         aria-valuemax="100">
                    </div>
                </div>
                <p id="aws-progress-text" class="progress-text mt-2"></p>
            </div>

            {# Operation Tabs #}
            <ul class="nav nav-tabs mt-4" role="tablist">
                <li class="nav-item">
                    <a class="nav-link active" data-bs-toggle="tab" href="#update-hosts">
                        Update Hosts
                    </a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" data-bs-toggle="tab" href="#upgrade-library">
                        Upgrade Library
                    </a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" data-bs-toggle="tab" href="#upgrade-collaboration">
                        Upgrade Collaboration
                    </a>
                </li>
            </ul>

            {# Tab Content #}
            <div class="tab-content mt-3">
                {# Update Hosts Tab #}
                <div id="update-hosts" class="tab-pane fade show active">
                    <form data-aws-operation="update-hosts">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="update-env-id" class="form-label">Environment ID</label>
                                    <input type="text" class="form-control" id="update-env-id" 
                                           name="env_id" required placeholder="e.g., 12345">
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="update-username" class="form-label">Username</label>
                                    <input type="text" class="form-control" id="update-username" 
                                           name="username" required value="mstr">
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="update-password" class="form-label">Password</label>
                                    <input type="password" class="form-control" id="update-password" 
                                           name="password" required>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="update-api-key" class="form-label">API Key (Optional)</label>
                                    <input type="text" class="form-control" id="update-api-key" 
                                           name="api_key" placeholder="Leave empty to use default">
                                </div>
                            </div>
                        </div>
                        <button type="submit" class="btn btn-primary">
                            <i class="fas fa-sync-alt"></i> Update Hosts File
                        </button>
                    </form>
                </div>

                {# Upgrade Library Tab #}
                <div id="upgrade-library" class="tab-pane fade">
                    <form data-aws-operation="upgrade-library">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-env-id" class="form-label">Environment ID</label>
                                    <input type="text" class="form-control" id="library-env-id" 
                                           name="env_id" required placeholder="e.g., 12345">
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-username" class="form-label">Username</label>
                                    <input type="text" class="form-control" id="library-username" 
                                           name="username" required value="mstr">
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-password" class="form-label">Password</label>
                                    <input type="password" class="form-control" id="library-password" 
                                           name="password" required>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-api-key" class="form-label">API Key (Optional)</label>
                                    <input type="text" class="form-control" id="library-api-key" 
                                           name="api_key" placeholder="Leave empty to use default">
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-branch" class="form-label">Branch</label>
                                    <select class="form-select" id="library-branch" name="branch">
                                        <option value="m2021">M2021</option>
                                        <option value="m2022">M2022</option>
                                        <option value="m2023">M2023</option>
                                        <option value="m2512" selected>M2512</option>
                                    </select>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="library-download-link" class="form-label">
                                        Download Link (Optional - overrides branch)
                                    </label>
                                    <input type="url" class="form-control" id="library-download-link" 
                                           name="download_link" placeholder="Direct URL to .war file">
                                </div>
                            </div>
                        </div>
                        <button type="submit" class="btn btn-primary">
                            <i class="fas fa-upload"></i> Upgrade Library
                        </button>
                    </form>
                </div>

                {# Upgrade Collaboration Tab #}
                <div id="upgrade-collaboration" class="tab-pane fade">
                    <form data-aws-operation="upgrade-collaboration">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-env-id" class="form-label">Environment ID</label>
                                    <input type="text" class="form-control" id="collab-env-id" 
                                           name="env_id" required placeholder="e.g., 12345">
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-username" class="form-label">Username</label>
                                    <input type="text" class="form-control" id="collab-username" 
                                           name="username" required value="mstr">
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-password" class="form-label">Password</label>
                                    <input type="password" class="form-control" id="collab-password" 
                                           name="password" required>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-api-key" class="form-label">API Key (Optional)</label>
                                    <input type="text" class="form-control" id="collab-api-key" 
                                           name="api_key" placeholder="Leave empty to use default">
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-branch" class="form-label">Branch</label>
                                    <select class="form-select" id="collab-branch" name="branch">
                                        <option value="m2021">M2021</option>
                                        <option value="m2022">M2022</option>
                                        <option value="m2023">M2023</option>
                                        <option value="m2512" selected>M2512</option>
                                    </select>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="mb-3">
                                    <label for="collab-download-link" class="form-label">
                                        Download Link (Optional - overrides branch)
                                    </label>
                                    <input type="url" class="form-control" id="collab-download-link" 
                                           name="download_link" placeholder="Direct URL to .zip file">
                                </div>
                            </div>
                        </div>
                        <button type="submit" class="btn btn-primary">
                            <i class="fas fa-upload"></i> Upgrade Collaboration
                        </button>
                    </form>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block extra_js %}
    {% webpack_js 'aws_operations' %}
{% endblock %}
```

---

### 7. Webpack Configuration

Update `webpack.config.js`:

```javascript
module.exports = {
    entry: {
        // ... existing entries
        aws_operations: [
            './static/aws_helper/js/config.js',
            './static/aws_helper/js/components/aws-operation-form.js',
            './static/aws_helper/css/aws-operations.css'
        ]
    },
    output: {
        filename: '[name].[contenthash].js',
        path: path.resolve(__dirname, 'static/dist'),
        clean: true
    },
    // ... rest of config
};
```

---

## Component Dependencies

| Component | Dependencies | Purpose |
|-----------|--------------|---------|
| `config.js` | None | Centralized configuration for endpoints and settings |
| `aws-api-client.js` | `config.js`<br>`/static/js/utils/api-client.js`<br>`/static/js/utils/logger.js` | HTTP API calls and polling logic |
| `aws-task-monitor.js` | `aws-api-client.js`<br>`/static/js/utils/logger.js` | HTTP polling progress tracking wrapper |
| `aws-operation-form.js` | `aws-task-monitor.js`<br>`aws-api-client.js`<br>`config.js`<br>`/static/js/utils/notification.js` | Form handling + UI |

---

## Benefits of HTTP Polling (vs WebSocket)

| Benefit | Description |
|---------|-------------|
| **Simplicity** | No WebSocket complexity, easier to debug and maintain |
| **Reliability** | HTTP polling is universally supported across all browsers and networks |
| **Persistence** | Task state survives page refreshes via Redis-backed Celery state |
| **Compatibility** | Works with all firewalls and proxies (no WebSocket port issues) |
| **Scalability** | Lower server resource usage compared to maintaining WebSocket connections |
| **Resilience** | Automatic retry on temporary errors without user intervention |
| **No Django Channels** | Avoids additional infrastructure (Channels, Daphne, ASGI routing) |

---

## Deprecated: WebSocket Consumers

### File to Remove: `qm_app/views/aws_views/consumers.py`

The previous implementation used Django Channels WebSocket consumers for real-time progress updates. With the migration to Celery HTTP polling, this file is **deprecated and should be removed**.

#### Previous WebSocket Architecture (DEPRECATED)

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (OLD)                          │
│              WebSocket Connection Manager                   │
└────────────────┬────────────────────────────────────────────┘
                 │ ws://host/ws/aws/task/<task_id>/
                 ▼
┌─────────────────────────────────────────────────────────────┐
│              Django Channels (DEPRECATED)                   │
│    AWSTaskConsumer - Task-specific WebSocket                │
│    AWSGeneralConsumer - General AWS WebSocket               │
└─────────────────────────────────────────────────────────────┘
```

#### Deprecated Components in `consumers.py`

| Component | Purpose | Replacement |
|-----------|---------|-------------|
| `AWSTaskConsumer` | WebSocket consumer for task-specific progress updates | `AWSApiClient.pollTask()` HTTP polling |
| `AWSGeneralConsumer` | General WebSocket for AWS notifications | HTTP polling + toast notifications |
| `task_progress()` | WebSocket handler for progress events | HTTP `GET /api/aws/task-status/<task_id>/` |
| `task_complete()` | WebSocket handler for completion events | HTTP polling with `SUCCESS` state |
| `task_error()` | WebSocket handler for error events | HTTP polling with `FAILURE` state |

#### Migration Steps for consumers.py

1. **Verify no active WebSocket usage**:
   ```bash
   # Search for WebSocket references in frontend
   grep -r "WebSocket\|ws://" static/aws_helper/
   grep -r "AWSTaskConsumer\|AWSGeneralConsumer" qm_app/
   ```

2. **Remove WebSocket URL routing** (if exists):
   ```python
   # Remove from qm_app/routing.py or similar
   # DELETE these patterns:
   # websocket_urlpatterns = [
   #     re_path(r'ws/aws/task/(?P<task_id>[^/]+)/$', AWSTaskConsumer.as_asgi()),
   #     re_path(r'ws/aws/$', AWSGeneralConsumer.as_asgi()),
   # ]
   ```

3. **Remove the consumers.py file**:
   ```bash
   rm qm_app/views/aws_views/consumers.py
   ```

4. **Update ASGI configuration** (if applicable):
   ```python
   # Remove AWS WebSocket routing from quality_management/asgi.py
   # Keep only HTTP routing for AWS endpoints
   ```

5. **Remove Django Channels dependencies** (if no longer needed elsewhere):
   ```bash
   # Only if no other features use Django Channels
   pip uninstall channels channels-redis
   # Remove from requirements.txt
   ```

#### Code Comparison: WebSocket vs HTTP Polling

**Old WebSocket Consumer (DEPRECATED)**:

```python
# qm_app/views/aws_views/consumers.py (TO BE REMOVED)
class AWSTaskConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.task_id = self.scope['url_route']['kwargs']['task_id']
        self.room_group_name = f'aws_task_{self.task_id}'
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def task_progress(self, event):
        await self.send(text_data=json.dumps({
            'type': 'progress',
            'message': event['message'],
            'progress': event.get('progress'),
            'task_id': event['task_id']
        }))
```

**New HTTP Polling (REPLACEMENT)**:

```javascript
// static/aws_helper/js/services/aws-api-client.js
pollTask(taskId, { onProgress, onComplete, onError } = {}) {
    const poll = async () => {
        const status = await this.getTaskStatus(taskId);
        switch (status.state) {
            case 'PROGRESS':
                onProgress?.(status);
                setTimeout(poll, this.pollInterval);
                break;
            case 'SUCCESS':
                onComplete?.(status);
                break;
            case 'FAILURE':
                onError?.(status);
                break;
        }
    };
    poll();
}
```

#### Backend Task Progress (No Change Needed)

The Celery task still uses `self.update_state()` which stores progress in Redis. The HTTP polling endpoint reads from the same Redis state:

```python
# qm_app/services/aws_service/tasks.py (unchanged)
@shared_task(bind=True)
def update_hosts_task(self, env_id, username, password, api_key=None):
    self.update_state(
        state='PROGRESS',
        meta={'progress': 50, 'message': 'Processing...'}
    )
    # ... task logic
```

```python
# qm_app/views/aws_views/views.py - HTTP status endpoint
def get_task_status(request, task_id):
    """HTTP endpoint replaces WebSocket consumer"""
    from celery.result import AsyncResult
    result = AsyncResult(task_id)
    return JsonResponse({
        'state': result.state,
        'progress': result.info.get('progress', 0) if result.info else 0,
        'message': result.info.get('message', '') if result.info else ''
    })
```

---

## Testing Checklist

### Unit Tests

- [ ] `AWSApiClient` methods return correct response format
- [ ] `AWSApiClient.pollTask()` respects max attempts limit
- [ ] `AWSTaskMonitor` starts and stops polling correctly
- [ ] `AWSOperationForm` validates form inputs
- [ ] Progress callbacks receive correct data format

### Integration Tests

- [ ] Form submission triggers Celery task
- [ ] HTTP polling starts automatically after task submission
- [ ] Progress bar updates during task execution
- [ ] Task completion shows success notification
- [ ] Error handling displays proper messages
- [ ] Form state management (disable/enable) works correctly

### End-to-End Tests

- [ ] Complete update hosts operation
- [ ] Complete library upgrade operation
- [ ] Complete collaboration upgrade operation
- [ ] Page refresh maintains task tracking (via task_id storage)
- [ ] Multiple concurrent operations supported
- [ ] Rate limiting prevents abuse

### WebSocket Cleanup Verification

- [ ] `consumers.py` file removed from `qm_app/views/aws_views/`
- [ ] WebSocket URL routes removed from routing configuration
- [ ] No WebSocket references in frontend JavaScript (`grep -r "WebSocket" static/`)
- [ ] WebSocket endpoints return 404 (`ws://host/ws/aws/task/<task_id>/`)
- [ ] No Django Channels imports in AWS views
- [ ] Application starts without WebSocket-related errors

---

## Performance Considerations

### HTTP Polling

- **Polling Interval**: 2 seconds (configurable in `config.js`)
- **Maximum Duration**: 30 minutes (900 polls × 2s)
- **Connection Pooling**: Reuses HTTP connections via `ApiClient`
- **Cache Optimization**: Task results cached in Redis for 1 hour

### Metrics

| Metric | Target | Actual (Estimate) |
|--------|--------|-------------------|
| HTTP Poll Latency | < 500ms | ~200ms |
| Memory per Task | < 3MB | ~1.5MB |
| CPU per Task | < 3% | ~1.5% |

---

## Browser Compatibility

| Browser | Version | HTTP Polling | Notes |
|---------|---------|--------------|-------|
| Chrome | 90+ | ✅ | Full support |
| Firefox | 88+ | ✅ | Full support |
| Safari | 14+ | ✅ | Full support |
| Edge | 90+ | ✅ | Full support |
| IE 11 | N/A | ✅ | HTTP polling works |

---

## Security Considerations

### Input Validation

- Client-side validation (HTML5 + JavaScript)
- Server-side validation (DRF serializers)
- Rate limiting (3 requests per 5 minutes)

### Credential Handling

- Passwords never logged or cached
- HTTPS required in production
- API keys validated against whitelist

---

## Migration Path

### Phase 1: Setup (Day 1)
1. Create directory structure
2. Create `config.js` with all API endpoints and settings
3. Copy shared utilities (`api-client.js`, `logger.js`)
4. Set up Webpack entry point

### Phase 2: Core Components (Day 2-3)
1. Implement `aws-api-client.js` with polling
2. Implement `aws-task-monitor.js` wrapper
3. Unit tests for each component

### Phase 3: UI Components (Day 4-5)
1. Implement `aws-operation-form.js`
2. Create HTML template
3. Add CSS styling

### Phase 4: WebSocket Cleanup (Day 6)
1. Remove WebSocket frontend code (if any)
2. Remove `qm_app/views/aws_views/consumers.py`
3. Remove WebSocket URL routing from `routing.py`
4. Update ASGI configuration to remove AWS WebSocket routes
5. Remove unused Django Channels dependencies (if no other features use it)
6. Update `__init__.py` files to remove consumer imports

### Phase 5: Testing (Day 7-8)
1. Integration testing
2. End-to-end testing
3. Browser compatibility testing
4. Verify WebSocket routes return 404 (removed)

### Phase 6: Deployment (Day 9)
1. Deploy to staging
2. User acceptance testing
3. Deploy to production
4. Monitor and optimize

---

## Troubleshooting

### Progress Not Updating

**Symptom**: Progress bar stuck at 0%

**Solutions**:
- Check browser console for errors
- Verify task status endpoint returns data (`GET /api/aws/task-status/<task_id>/`)
- Check Celery worker is running (`celery -A quality_management inspect active`)
- Verify task_id is correct

### Task Timeout

**Symptom**: Operation times out after 30 minutes

**Solutions**:
- Check Celery time limits in settings
- Verify SSH connections are stable
- Check server network connectivity
- Review task logs for bottlenecks

### Polling Stops Prematurely

**Symptom**: Polling stops before task completes

**Solutions**:
- Check browser console for JavaScript errors
- Verify network connectivity
- Check for rate limiting issues
- Review task state in Redis (`redis-cli GET celery-task-meta-<task_id>`)

### WebSocket Migration Issues

**Symptom**: Application errors after removing `consumers.py`

**Solutions**:
- Check for remaining WebSocket imports: `grep -r "from.*consumers import" qm_app/`
- Verify `__init__.py` doesn't import consumers: `cat qm_app/views/aws_views/__init__.py`
- Check ASGI routing for WebSocket references: `cat quality_management/asgi.py`
- Remove any WebSocket URL patterns from routing configuration

**Symptom**: Frontend still trying to connect via WebSocket

**Solutions**:
- Search for WebSocket references: `grep -r "WebSocket\|ws://" static/aws_helper/`
- Clear browser cache and reload
- Verify Webpack has rebuilt with new HTTP polling code
- Check for cached service worker (if applicable)

**Symptom**: Django Channels import errors after removal

**Solutions**:
- Check if other features still use Django Channels before uninstalling
- If needed, keep `channels` in requirements.txt for other features
- Only remove `channels-redis` if Redis channel layer is not needed elsewhere

---

## Related Documentation

- [Backend Celery Refactoring](./BACKEND_CELERY_REFACTORING.md) - Backend implementation guide
- [Development Workflow](../../../../.cursor/rules/development-workflow.mdc) - Development process
- [Frontend Conventions](../../../../.cursor/rules/frontend-conventions.mdc) - Coding standards

---

## Next Steps

After completing the frontend implementation:

1. Integration testing with backend
2. Performance optimization
3. User documentation
4. Training materials
5. Production deployment
