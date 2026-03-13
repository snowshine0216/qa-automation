/**
 * Image Viewer Component
 * Handles image modal display and zoom functionality
 */

import CONFIG from '../config.js';

export class ImageViewer {
    constructor(options = {}) {
        this.modalId = options.modalId || 'imageModal';
        this.currentImage = null;
        this.bsModal = null;
        
        // Create modal element if it doesn't exist
        this.ensureModalExists();
    }

    /**
     * Ensure the modal element exists in the DOM
     */
    ensureModalExists() {
        let modalElement = document.getElementById(this.modalId);
        
        if (!modalElement) {
            // Create modal HTML
            const modalHtml = `
                <div class="modal fade" id="${this.modalId}" tabindex="-1" aria-labelledby="${this.modalId}Label" aria-hidden="true" style="z-index: 1060;">
                    <div class="modal-dialog modal-xl modal-dialog-centered">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h5 class="modal-title" id="${this.modalId}Label">Image</h5>
                                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                            </div>
                            <div class="modal-body" id="${this.modalId}Body">
                                <!-- Content will be inserted here -->
                            </div>
                        </div>
                    </div>
                </div>
            `;
            
            // Append to body
            document.body.insertAdjacentHTML('beforeend', modalHtml);
            modalElement = document.getElementById(this.modalId);
        }
        
        this.modalElement = modalElement;
    }

    /**
     * Show image in modal
     * @param {string} imageUrl - Image URL
     * @param {string} title - Image title
     */
    show(imageUrl, title = 'Image') {
        if (!imageUrl) {
            console.error('No image URL provided');
            return;
        }

        this.currentImage = imageUrl;

        // Update modal title
        const titleElement = this.modalElement.querySelector('.modal-title');
        if (titleElement) {
            titleElement.textContent = title;
        }

        // Update modal body
        const bodyElement = this.modalElement.querySelector('.modal-body');
        if (bodyElement) {
            bodyElement.innerHTML = this.createModalBody(imageUrl, title);
        }

        // Show modal using Bootstrap
        if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            this.bsModal = new bootstrap.Modal(this.modalElement);
            
            // Clean up backdrop when modal is hidden
            this.modalElement.addEventListener('hidden.bs.modal', () => {
                // Remove any lingering backdrops
                const backdrops = document.querySelectorAll('.modal-backdrop');
                backdrops.forEach(backdrop => {
                    // Only remove backdrops without a corresponding visible modal
                    const visibleModals = document.querySelectorAll('.modal.show');
                    if (visibleModals.length === 0) {
                        backdrop.remove();
                    }
                });
                // Ensure body doesn't have modal-open class if no modals are visible
                const remainingModals = document.querySelectorAll('.modal.show');
                if (remainingModals.length === 0) {
                    document.body.classList.remove('modal-open');
                    document.body.style.overflow = '';
                    document.body.style.paddingRight = '';
                }
            }, { once: true });
            
            this.bsModal.show();
            
            // Ensure backdrop has higher z-index than test details modal
            setTimeout(() => {
                const backdrops = document.querySelectorAll('.modal-backdrop');
                if (backdrops.length > 0) {
                    // Set z-index for the last (topmost) backdrop
                    const lastBackdrop = backdrops[backdrops.length - 1];
                    lastBackdrop.style.zIndex = '1059';
                }
            }, 50);
        }

        // Attach event listeners after modal is shown
        setTimeout(() => this.attachEventListeners(), 100);
    }

    /**
     * Create modal body HTML
     * @param {string} imageUrl - Image URL
     * @param {string} title - Image title
     * @returns {string} HTML content
     */
    createModalBody(imageUrl, title) {
        return `
            <div class="image-viewer-container">
                <div class="image-viewer-toolbar">
                    <button class="btn btn-sm btn-outline-secondary" id="zoomIn">
                        <i class="fas fa-search-plus"></i> Zoom In
                    </button>
                    <button class="btn btn-sm btn-outline-secondary" id="zoomOut">
                        <i class="fas fa-search-minus"></i> Zoom Out
                    </button>
                    <button class="btn btn-sm btn-outline-secondary" id="resetZoom">
                        <i class="fas fa-undo"></i> Reset
                    </button>
                    <a href="${imageUrl}" target="_blank" class="btn btn-sm btn-outline-primary">
                        <i class="fas fa-external-link-alt"></i> Open in New Tab
                    </a>
                </div>
                <div class="image-viewer-content" id="imageViewerContent">
                    <img src="${imageUrl}" alt="${title}" class="img-fluid" id="viewerImage" />
                </div>
            </div>
            <style>
                .image-viewer-container {
                    max-height: 80vh;
                    display: flex;
                    flex-direction: column;
                }
                .image-viewer-toolbar {
                    padding: 10px;
                    border-bottom: 1px solid #dee2e6;
                    display: flex;
                    gap: 5px;
                    flex-wrap: wrap;
                }
                .image-viewer-content {
                    flex: 1;
                    overflow: auto;
                    padding: 20px;
                    text-align: center;
                    background: #f8f9fa;
                }
                #viewerImage {
                    transition: transform 0.3s ease;
                    cursor: zoom-in;
                    max-width: 100%;
                    height: auto;
                }
                #viewerImage.zoomed {
                    cursor: zoom-out;
                }
            </style>
        `;
    }

    /**
     * Attach event listeners to zoom controls
     */
    attachEventListeners() {
        const zoomInBtn = document.getElementById('zoomIn');
        const zoomOutBtn = document.getElementById('zoomOut');
        const resetBtn = document.getElementById('resetZoom');
        const image = document.getElementById('viewerImage');

        if (!image) return;

        let scale = 1;

        if (zoomInBtn) {
            zoomInBtn.addEventListener('click', () => {
                scale = Math.min(scale + 0.25, 3);
                image.style.transform = `scale(${scale})`;
                image.classList.add('zoomed');
            });
        }

        if (zoomOutBtn) {
            zoomOutBtn.addEventListener('click', () => {
                scale = Math.max(scale - 0.25, 0.5);
                image.style.transform = `scale(${scale})`;
                if (scale === 1) {
                    image.classList.remove('zoomed');
                }
            });
        }

        if (resetBtn) {
            resetBtn.addEventListener('click', () => {
                scale = 1;
                image.style.transform = 'scale(1)';
                image.classList.remove('zoomed');
            });
        }

        // Click image to toggle zoom
        image.addEventListener('click', () => {
            if (scale === 1) {
                scale = 2;
                image.classList.add('zoomed');
            } else {
                scale = 1;
                image.classList.remove('zoomed');
            }
            image.style.transform = `scale(${scale})`;
        });
    }

    /**
     * Hide the modal
     */
    hide() {
        if (this.bsModal) {
            this.bsModal.hide();
        }
        this.currentImage = null;
    }
}

export default ImageViewer;
