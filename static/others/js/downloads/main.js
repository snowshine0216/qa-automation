/**
 * Downloads Management - Main Entry Point
 * Orchestrates all components for downloads page
 */

import CONFIG from './config.js';
import DownloadsAPI from './services/downloads-api.js';
import FileListComponent from './components/file-list.js';
import UploadManagerComponent from './components/upload-manager.js';
import DeleteModalComponent from './components/delete-modal.js';
import { showToast } from './components/toast.js';

class DownloadsManager {
    constructor() {
        // Get authentication state from page data attribute
        const pageData = document.getElementById('downloadsPageData');
        this.isAuthenticated = pageData?.dataset.authenticated === 'true';
        
        // Initialize API service
        this.api = new DownloadsAPI();
        
        // Components initialized in init()
        this.fileList = null;
        this.uploadManager = null;
        this.deleteModal = null;
    }

    /**
     * Initialize the application
     */
    init() {
        console.log('Initializing Downloads Manager...');
        console.log('User authenticated:', this.isAuthenticated);

        // Initialize components
        this.initFileList();
        this.initUploadManager();
        
        // Only init delete modal if authenticated
        if (this.isAuthenticated) {
            this.initDeleteModal();
        }
        
        // Setup event listeners
        this.setupEventListeners();
        
        // Load initial data
        this.loadFiles();
        
        console.log('Downloads Manager ready');
    }

    /**
     * Initialize file list component
     */
    initFileList() {
        this.fileList = new FileListComponent({
            tableBody: document.getElementById('filesTableBody'),
            tableContainer: document.getElementById('filesTableContainer'),
            loadingSpinner: document.getElementById('loadingSpinner'),
            emptyState: document.getElementById('emptyState'),
            fileCountBadge: document.getElementById('fileCount'),
            isAuthenticated: this.isAuthenticated,
            onDownload: (filename) => this.handleDownload(filename),
            onDelete: (filename) => this.handleDeleteRequest(filename)
        });
    }

    /**
     * Initialize upload manager component
     */
    initUploadManager() {
        this.uploadManager = new UploadManagerComponent({
            uploadSection: document.getElementById('uploadSection'),
            uploadForm: document.getElementById('uploadForm'),
            fileInput: document.getElementById('fileInput'),
            uploadBtn: document.getElementById('uploadBtn'),
            submitBtn: document.getElementById('uploadSubmitBtn'),
            cancelBtn: document.getElementById('uploadCancelBtn'),
            progressContainer: document.getElementById('uploadProgress'),
            progressBar: document.getElementById('uploadProgressBar'),
            onUpload: (file) => this.api.uploadFile(file),
            onComplete: () => this.loadFiles(),
            showToast: showToast
        });
    }

    /**
     * Initialize delete modal component
     */
    initDeleteModal() {
        this.deleteModal = new DeleteModalComponent({
            modalId: 'deleteModal',
            onConfirm: (filename) => this.handleDelete(filename),
            showToast: showToast
        });
    }

    /**
     * Setup global event listeners
     */
    setupEventListeners() {
        // Refresh button
        const refreshBtn = document.getElementById('refreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadFiles());
        }
    }

    /**
     * Load and display files
     */
    async loadFiles() {
        this.fileList.showLoading();
        
        try {
            const response = await this.api.listFiles();
            
            if (response.success) {
                this.fileList.render(response.files);
            } else {
                showToast('Error loading files: ' + response.error, 'error');
                this.fileList.hideLoading();
            }
        } catch (error) {
            console.error('Error loading files:', error);
            showToast('Failed to load files. Please try again.', 'error');
            this.fileList.hideLoading();
        }
    }

    /**
     * Handle file download
     * @param {string} filename - File name to download
     */
    handleDownload(filename) {
        const url = this.api.getDownloadUrl(filename);
        window.location.href = url;
        showToast(`Downloading ${filename}...`, 'info');
    }

    /**
     * Handle delete request (show confirmation)
     * @param {string} filename - File name to delete
     */
    handleDeleteRequest(filename) {
        if (!this.isAuthenticated) {
            showToast('You must be logged in to delete files', 'error');
            return;
        }
        
        if (this.deleteModal) {
            this.deleteModal.show(filename);
        }
    }

    /**
     * Handle confirmed delete action
     * @param {string} filename - File name to delete
     */
    async handleDelete(filename) {
        await this.api.deleteFile(filename);
        await this.loadFiles();
    }
}

// Initialize on DOMContentLoaded
document.addEventListener('DOMContentLoaded', () => {
    const manager = new DownloadsManager();
    manager.init();
});








