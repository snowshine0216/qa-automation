/**
 * Downloads Management - Upload Manager Component
 * Handles file upload form and multiple file uploads
 */

export class UploadManagerComponent {
    /**
     * @param {object} options - Component options
     * @param {HTMLElement} options.uploadSection - Upload section container
     * @param {HTMLFormElement} options.uploadForm - Upload form element
     * @param {HTMLInputElement} options.fileInput - File input element
     * @param {HTMLButtonElement} options.uploadBtn - Upload toggle button
     * @param {HTMLButtonElement} options.submitBtn - Submit button
     * @param {HTMLButtonElement} options.cancelBtn - Cancel button
     * @param {HTMLElement} options.progressContainer - Progress container
     * @param {HTMLElement} options.progressBar - Progress bar element
     * @param {Function} options.onUpload - Upload callback (returns Promise)
     * @param {Function} options.onComplete - Completion callback
     * @param {Function} options.showToast - Toast notification function
     */
    constructor(options) {
        this.uploadSection = options.uploadSection;
        this.uploadForm = options.uploadForm;
        this.fileInput = options.fileInput;
        this.uploadBtn = options.uploadBtn;
        this.submitBtn = options.submitBtn;
        this.cancelBtn = options.cancelBtn;
        this.progressContainer = options.progressContainer;
        this.progressBar = options.progressBar;
        this.onUpload = options.onUpload;
        this.onComplete = options.onComplete;
        this.showToast = options.showToast;
        
        this.isUploading = false;
        this.init();
    }

    /**
     * Initialize component event listeners
     */
    init() {
        // Show upload form
        this.uploadBtn.addEventListener('click', () => {
            this.show();
        });
        
        // Cancel upload
        this.cancelBtn.addEventListener('click', () => {
            this.hide();
        });
        
        // Handle form submit
        this.uploadForm.addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleUpload();
        });
    }

    /**
     * Show upload section
     */
    show() {
        this.uploadSection.style.display = 'block';
        this.fileInput.focus();
    }

    /**
     * Hide upload section and reset form
     */
    hide() {
        this.uploadSection.style.display = 'none';
        this.uploadForm.reset();
        this.progressContainer.style.display = 'none';
        this.progressBar.style.width = '0%';
        this.progressBar.textContent = '';
    }

    /**
     * Handle multiple file upload
     */
    async handleUpload() {
        const files = this.fileInput.files;
        
        if (!files || files.length === 0) {
            this.showToast('Please select at least one file to upload', 'warning');
            return;
        }

        this.isUploading = true;
        this.submitBtn.disabled = true;
        this.progressContainer.style.display = 'block';
        
        let successCount = 0;
        let failCount = 0;
        const totalFiles = files.length;
        const errorMessages = [];

        // Process files sequentially
        for (let i = 0; i < totalFiles; i++) {
            const file = files[i];
            
            // Update progress
            const progress = Math.round((i / totalFiles) * 100);
            this.progressBar.style.width = `${progress}%`;
            this.progressBar.textContent = `Uploading ${i + 1}/${totalFiles}...`;
            
            // Validate file
            if (!file || file.size === 0) {
                failCount++;
                errorMessages.push(`${file?.name || 'Unknown'}: File is empty`);
                continue;
            }
            
            try {
                await this.onUpload(file);
                successCount++;
            } catch (error) {
                failCount++;
                errorMessages.push(`${file.name}: ${error.message}`);
            }
        }

        // Complete
        this.progressBar.style.width = '100%';
        this.progressBar.textContent = 'Complete!';
        
        // Show result message
        if (successCount > 0 && failCount === 0) {
            this.showToast(`Successfully uploaded ${successCount} file(s)`, 'success');
        } else if (successCount > 0 && failCount > 0) {
            this.showToast(`Uploaded ${successCount} file(s), ${failCount} failed`, 'warning');
            console.warn('Upload errors:', errorMessages);
        } else {
            this.showToast(`All uploads failed: ${errorMessages.join(', ')}`, 'error');
        }

        // Reset after short delay
        setTimeout(() => {
            this.submitBtn.disabled = false;
            this.isUploading = false;
            
            if (successCount > 0) {
                this.hide();
                this.onComplete();
            } else {
                this.progressContainer.style.display = 'none';
            }
        }, 500);
    }
}

export default UploadManagerComponent;








