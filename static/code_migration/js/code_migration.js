/**
 * Code Migration Tool JavaScript
 * Handles file uploads, configuration management, and code migration processing
 */

class CodeMigrationTool {
    constructor() {
        this.uploadedFiles = [];
        this.defaultConfigs = null;
        this.currentResults = null;
        this.progressInterval = null;
        
        // Bind methods to ensure 'this' context is correct
        this.handleDragOver = this.handleDragOver.bind(this);
        this.handleDragLeave = this.handleDragLeave.bind(this);
        this.handleDrop = this.handleDrop.bind(this);
        this.handleFileSelect = this.handleFileSelect.bind(this);
        this.loadDefaultMappings = this.loadDefaultMappings.bind(this);
        this.loadDefaultSpec = this.loadDefaultSpec.bind(this);
        this.validateMappings = this.validateMappings.bind(this);
        this.startMigration = this.startMigration.bind(this);
        this.downloadAll = this.downloadAll.bind(this);
        
        this.init();
    }

    init() {
        console.log('Initializing CodeMigrationTool...');
        this.setupEventListeners();
        this.loadDefaultConfigs();
        this.updateProcessButton();
    }

    setupEventListeners() {
        try {
            // File upload events
            const uploadArea = document.getElementById('uploadArea');
            const fileInput = document.getElementById('fileInput');
            const selectFilesBtn = document.getElementById('selectFilesBtn');

            if (uploadArea) {
                // Remove existing listeners if any (though usually not needed if init runs once)
                uploadArea.removeEventListener('dragover', this.handleDragOver);
                uploadArea.removeEventListener('dragleave', this.handleDragLeave);
                uploadArea.removeEventListener('drop', this.handleDrop);
                
                uploadArea.addEventListener('dragover', this.handleDragOver);
                uploadArea.addEventListener('dragleave', this.handleDragLeave);
                uploadArea.addEventListener('drop', this.handleDrop);
            }
            
            if (selectFilesBtn && fileInput) {
                // Direct click handler, no cloning
                selectFilesBtn.onclick = (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    fileInput.click();
                };
            }

            if (fileInput) {
                fileInput.addEventListener('change', this.handleFileSelect);
            }

            // Configuration events
            const loadDefaultMappingsBtn = document.getElementById('loadDefaultMappings');
            const loadDefaultSpecBtn = document.getElementById('loadDefaultSpec');
            const validateMappingsBtn = document.getElementById('validateMappings');
            const processBtn = document.getElementById('processBtn');
            const downloadAllBtn = document.getElementById('downloadAllBtn');

            if (loadDefaultMappingsBtn) {
                loadDefaultMappingsBtn.addEventListener('click', this.loadDefaultMappings);
            }
            if (loadDefaultSpecBtn) {
                loadDefaultSpecBtn.addEventListener('click', this.loadDefaultSpec);
            }
            if (validateMappingsBtn) {
                validateMappingsBtn.addEventListener('click', this.validateMappings);
            }
            
            if (processBtn) {
                // Direct click handler
                processBtn.onclick = (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    this.startMigration();
                };
            }
            
            if (downloadAllBtn) {
                downloadAllBtn.addEventListener('click', this.downloadAll);
            }

            console.log('Event listeners setup completed');

        } catch (error) {
            console.error('Error setting up event listeners:', error);
        }
    }

    // Drag and Drop Handlers
    handleDragOver(e) {
        e.preventDefault();
        e.stopPropagation();
        e.currentTarget.classList.add('dragover');
    }

    handleDragLeave(e) {
        e.preventDefault();
        e.stopPropagation();
        e.currentTarget.classList.remove('dragover');
    }

    handleDrop(e) {
        e.preventDefault();
        e.stopPropagation();
        e.currentTarget.classList.remove('dragover');
        
        const files = Array.from(e.dataTransfer.files);
        this.processFiles(files);
    }

    handleFileSelect(e) {
        const files = Array.from(e.target.files);
        if (files.length > 0) {
            this.processFiles(files);
            // Clear the input to allow selecting the same file again if needed
            e.target.value = '';
        }
    }

    // File Processing
    async processFiles(files) {
        const formData = new FormData();
        
        files.forEach((file, index) => {
            formData.append(`file_${index}`, file);
        });

        try {
            this.showLoading('Uploading files...');
            
            const response = await fetch('/code-migration/upload/', {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const result = await response.json();
            
            if (result.success) {
                this.uploadedFiles = [...this.uploadedFiles, ...result.files];
                this.updateUploadedFilesList();
                this.updateProcessButton();
                this.showSuccess('Files uploaded successfully!');
            } else {
                this.showError('Upload failed: ' + result.error);
            }
        } catch (error) {
            this.showError('Upload error: ' + error.message);
        } finally {
            this.hideLoading();
        }
    }

    updateUploadedFilesList() {
        const container = document.getElementById('uploadedFilesList');
        
        if (this.uploadedFiles.length === 0) {
            container.innerHTML = '<p class="text-muted">No files uploaded yet</p>';
            return;
        }

        const filesHtml = this.uploadedFiles.map(file => `
            <div class="file-item" data-path="${file.path}">
                <div class="file-info">
                    <div class="file-name">${file.filename}</div>
                    <div class="file-size">${this.formatFileSize(file.size)}</div>
                </div>
                <div class="file-actions">
                    <button type="button" class="btn btn-outline-danger btn-file-action" 
                            onclick="window.codeMigrationTool.removeFile('${file.path}')">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div>
        `).join('');

        container.innerHTML = filesHtml;
    }

    removeFile(filePath) {
        this.uploadedFiles = this.uploadedFiles.filter(file => file.path !== filePath);
        this.updateUploadedFilesList();
        this.updateProcessButton();
    }

    // Configuration Management
    async loadDefaultConfigs() {
        try {
            const response = await fetch('/code-migration/configs/');
            const result = await response.json();
            
            if (result.success) {
                this.defaultConfigs = result;
            } else {
                console.error('Failed to load default configs:', result.error);
            }
        } catch (error) {
            console.error('Error loading configs:', error);
        }
    }

    loadDefaultMappings() {
        if (this.defaultConfigs && this.defaultConfigs.code_mappings) {
            const mappingsTextarea = document.getElementById('codeMappings');
            mappingsTextarea.value = JSON.stringify(this.defaultConfigs.code_mappings, null, 2);
            this.validateMappings();
        }
    }

    loadDefaultSpec() {
        if (this.defaultConfigs && this.defaultConfigs.example_spec) {
            const specTextarea = document.getElementById('exampleSpec');
            specTextarea.value = this.defaultConfigs.example_spec;
        }
    }

    validateMappings() {
        const mappingsTextarea = document.getElementById('codeMappings');
        const validationDiv = document.getElementById('mappingsValidation');
        
        try {
            JSON.parse(mappingsTextarea.value);
            validationDiv.innerHTML = '<i class="fas fa-check"></i> Valid JSON';
            validationDiv.className = 'form-text validation-success';
            return true;
        } catch (error) {
            validationDiv.innerHTML = `<i class="fas fa-times"></i> Invalid JSON: ${error.message}`;
            validationDiv.className = 'form-text validation-error';
            return false;
        }
    }

    // Migration Processing
    async startMigration() {
        if (this.uploadedFiles.length === 0) {
            this.showError('Please upload at least one file');
            return;
        }

        const mappingsTextarea = document.getElementById('codeMappings');
        if (mappingsTextarea.value.trim() && !this.validateMappings()) {
            this.showError('Please fix JSON validation errors before proceeding');
            return;
        }
        
        const processBtn = document.getElementById('processBtn');
        if (processBtn) {
            processBtn.disabled = true;
            processBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
        }

        const debugMode = document.getElementById('debugMode').checked;
        const codeMappings = document.getElementById('codeMappings').value.trim();
        const exampleSpec = document.getElementById('exampleSpec').value.trim();
        const filePaths = this.uploadedFiles.map(file => file.path);

        const requestData = {
            debug: debugMode,
            code_mappings_content: codeMappings || null,
            example_spec_content: exampleSpec || null,
            uploaded_file_paths: filePaths
        };

        try {
            this.showProgress('Starting migration...');
            
            const response = await fetch('/code-migration/process/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify(requestData)
            });

            const result = await response.json();
            
            if (result.success) {
                this.currentResults = result.result;
                this.showResults(result.result);
            } else {
                this.showError('Migration failed: ' + result.error);
            }
        } catch (error) {
            this.showError('Migration error: ' + error.message);
        } finally {
            this.hideProgress();
            
            if (processBtn) {
                processBtn.disabled = false;
                processBtn.innerHTML = '<i class="fas fa-play"></i> Start Migration';
            }
        }
    }

    // UI State Management
    updateProcessButton() {
        const processBtn = document.getElementById('processBtn');
        if (processBtn) {
            const shouldDisable = this.uploadedFiles.length === 0;
            processBtn.disabled = shouldDisable;
        }
    }

    showProgress(message) {
        const progressContainer = document.getElementById('progressContainer');
        const progressText = document.getElementById('progressText');
        const resultsContainer = document.getElementById('resultsContainer');
        const errorContainer = document.getElementById('errorContainer');
        
        if (progressText) progressText.textContent = message;
        if (progressContainer) progressContainer.style.display = 'block';
        if (resultsContainer) resultsContainer.style.display = 'none';
        if (errorContainer) errorContainer.style.display = 'none';
        
        this.animateProgress();
    }

    animateProgress() {
        const progressBar = document.querySelector('.progress-bar');
        if (!progressBar) return;
        
        let progress = 0;
        
        // Clear existing interval if any
        if (this.progressInterval) clearInterval(this.progressInterval);
        
        this.progressInterval = setInterval(() => {
            progress += Math.random() * 15;
            if (progress > 90) progress = 90;
            
            progressBar.style.width = progress + '%';
            progressBar.textContent = Math.round(progress) + '%';
        }, 500);
    }

    hideProgress() {
        const progressContainer = document.getElementById('progressContainer');
        if (progressContainer) progressContainer.style.display = 'none';
        
        if (this.progressInterval) {
            clearInterval(this.progressInterval);
            this.progressInterval = null;
        }
    }

    showLoading(message) {
        // Reuse showProgress for file uploads too
        this.showProgress(message);
    }

    hideLoading() {
        this.hideProgress();
    }

    showResults(results) {
        const resultsContainer = document.getElementById('resultsContainer');
        const resultsStats = document.getElementById('resultsStats');
        const generatedFilesList = document.getElementById('generatedFilesList');
        
        if (resultsStats) {
            resultsStats.textContent = `Processed ${results.files_processed} file(s) in ${results.debug_mode ? 'debug' : 'production'} mode.`;
        }
        
        // Collect all files and sort them by filename
        const allFiles = [];
        results.results.forEach(resultGroup => {
            if (Array.isArray(resultGroup)) {
                resultGroup.forEach(file => {
                    allFiles.push(file);
                });
            }
        });
        
        allFiles.sort((a, b) => a.filename.localeCompare(b.filename));
        this.displayedFiles = allFiles;
        
        const filesHtml = allFiles.map((file, index) => {
            return `
                <div class="generated-file-item" data-file-index="${index}">
                    <div class="generated-file-name">${file.filename}</div>
                    <div class="generated-file-preview">${this.truncateText(file.code, 100)}</div>
                </div>
            `;
        }).join('');
        
        if (generatedFilesList) {
            generatedFilesList.innerHTML = filesHtml || '<p class="text-muted">No files generated</p>';
            
            const fileItems = generatedFilesList.querySelectorAll('.generated-file-item');
            fileItems.forEach(item => {
                item.addEventListener('click', (e) => {
                    const fileIndex = parseInt(e.currentTarget.getAttribute('data-file-index'));
                    const file = this.displayedFiles[fileIndex];
                    if (file) {
                        this.showFileContent(file.filename, file.code);
                    }
                });
            });
        }
        
        if (resultsContainer) resultsContainer.style.display = 'block';
    }

    showFileContent(filename, code) {
        const modalEl = document.getElementById('resultsModal');
        if (!modalEl) return;
        
        const modal = new bootstrap.Modal(modalEl);
        const fileTabsList = document.getElementById('fileTabsList');
        const codeDisplay = document.getElementById('codeDisplay');
        const copyBtn = document.getElementById('copyCodeBtn');
        
        if (this.displayedFiles && this.displayedFiles.length > 1) {
            const tabsHtml = this.displayedFiles.map((file, index) => {
                const isActive = file.filename === filename ? 'active' : '';
                return `
                    <button type="button" class="list-group-item list-group-item-action ${isActive}" 
                            data-file-index="${index}">
                        <i class="fas fa-file-code"></i> ${file.filename}
                    </button>
                `;
            }).join('');
            
            if (fileTabsList) {
                fileTabsList.innerHTML = tabsHtml;
                const tabButtons = fileTabsList.querySelectorAll('.list-group-item');
                tabButtons.forEach(button => {
                    button.addEventListener('click', (e) => {
                        tabButtons.forEach(btn => btn.classList.remove('active'));
                        e.currentTarget.classList.add('active');
                        
                        const fileIndex = parseInt(e.currentTarget.getAttribute('data-file-index'));
                        const selectedFile = this.displayedFiles[fileIndex];
                        if (selectedFile) {
                            codeDisplay.innerHTML = '';
                            codeDisplay.textContent = selectedFile.code;
                            this.resetCopyButton(copyBtn);
                        }
                    });
                });
            }
        } else if (fileTabsList) {
            fileTabsList.innerHTML = `
                <button type="button" class="list-group-item list-group-item-action active">
                    <i class="fas fa-file-code"></i> ${filename}
                </button>
            `;
        }
        
        if (codeDisplay) {
            codeDisplay.innerHTML = '';
            codeDisplay.textContent = code;
        }
        
        this.setupCopyButton(copyBtn, codeDisplay);
        modal.show();
    }

    showError(message) {
        const errorContainer = document.getElementById('errorContainer');
        const errorMessage = document.getElementById('errorMessage');
        const progressContainer = document.getElementById('progressContainer');
        const resultsContainer = document.getElementById('resultsContainer');
        
        if (errorMessage) errorMessage.textContent = message;
        if (errorContainer) errorContainer.style.display = 'block';
        if (progressContainer) progressContainer.style.display = 'none';
        if (resultsContainer) resultsContainer.style.display = 'none';
    }

    showSuccess(message) {
        const alert = document.createElement('div');
        alert.className = 'alert alert-success alert-dismissible fade show position-fixed';
        alert.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
        alert.innerHTML = `
            <i class="fas fa-check-circle"></i> ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.body.appendChild(alert);
        setTimeout(() => {
            if (alert.parentNode) alert.parentNode.removeChild(alert);
        }, 3000);
    }

    downloadAll() {
        if (!this.currentResults || !this.currentResults.results) {
            this.showError('No results to download');
            return;
        }

        this.currentResults.results.forEach(resultGroup => {
            if (Array.isArray(resultGroup)) {
                resultGroup.forEach(file => {
                    this.downloadFile(file.filename, file.code);
                });
            }
        });
    }

    downloadFile(filename, content) {
        const blob = new Blob([content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    getCSRFToken() {
        let token = document.querySelector('[name=csrfmiddlewaretoken]');
        if (token) return token.value;
        
        token = document.querySelector('input[name=csrfmiddlewaretoken]');
        if (token) return token.value;
        
        token = document.querySelector('meta[name=csrf-token]');
        if (token) return token.getAttribute('content');
        
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [name, value] = cookie.trim().split('=');
            if (name === 'csrftoken') return value;
        }
        return '';
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    truncateText(text, maxLength) {
        if (text.length <= maxLength) return text;
        return text.substring(0, maxLength) + '...';
    }

    setupCopyButton(copyBtn, codeDisplay) {
        if (!copyBtn || !codeDisplay) return;
        
        // Use onclick to replace any existing handler
        copyBtn.onclick = async (e) => {
            e.preventDefault();
            e.stopPropagation();
            
            try {
                const textToCopy = codeDisplay.textContent || '';
                if (navigator.clipboard && window.isSecureContext) {
                    await navigator.clipboard.writeText(textToCopy);
                } else {
                    this.fallbackCopyToClipboard(textToCopy);
                }
                this.showCopySuccess(copyBtn);
            } catch (error) {
                console.error('Copy failed:', error);
                this.showCopyError(copyBtn);
            }
        };
    }

    fallbackCopyToClipboard(text) {
        const textArea = document.createElement('textarea');
        textArea.value = text;
        textArea.style.position = 'fixed';
        textArea.style.left = '-9999px';
        document.body.appendChild(textArea);
        textArea.focus();
        textArea.select();
        const successful = document.execCommand('copy');
        document.body.removeChild(textArea);
        if (!successful) throw new Error('Fallback copy failed');
    }

    showCopySuccess(copyBtn) {
        copyBtn.classList.add('copied');
        copyBtn.innerHTML = '<i class="fas fa-check"></i>';
        setTimeout(() => this.resetCopyButton(copyBtn), 2000);
    }

    showCopyError(copyBtn) {
        const originalHtml = copyBtn.innerHTML;
        copyBtn.innerHTML = '<i class="fas fa-times"></i>';
        setTimeout(() => {
            copyBtn.innerHTML = originalHtml;
        }, 2000);
    }

    resetCopyButton(copyBtn) {
        if (!copyBtn) return;
        copyBtn.classList.remove('copied');
        copyBtn.innerHTML = '<i class="fas fa-copy"></i>';
    }
}

// Initialize when DOM is loaded
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeCodeMigrationTool);
} else {
    initializeCodeMigrationTool(); // DOM already ready, run immediately
}

function initializeCodeMigrationTool() {
    if (!window.codeMigrationTool) {
        window.codeMigrationTool = new CodeMigrationTool();
    }
}