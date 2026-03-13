/**
 * Pagination Utility
 * Handles pagination logic and UI rendering
 */

import CONFIG from '../config.js';

export class Pagination {
    constructor(containerId, options = {}) {
        this.container = document.getElementById(containerId);
        this.currentPage = 1;
        this.itemsPerPage = options.itemsPerPage || CONFIG.pagination.defaultItemsPerPage;
        this.totalItems = 0;
        this.onPageChange = options.onPageChange || (() => { });
        this.onItemsPerPageChange = options.onItemsPerPageChange || (() => { });
    }

    /**
     * Set total number of items
     * @param {number} total - Total items
     */
    setTotalItems(total) {
        this.totalItems = total;
        this.currentPage = 1; // Reset to first page
        this.render();
    }

    /**
     * Get total number of pages
     * @returns {number} Total pages
     */
    getTotalPages() {
        return Math.ceil(this.totalItems / this.itemsPerPage);
    }

    /**
     * Go to specific page
     * @param {number} page - Page number
     */
    goToPage(page) {
        const totalPages = this.getTotalPages();

        if (page < 1) page = 1;
        if (page > totalPages) page = totalPages;

        if (page !== this.currentPage) {
            this.currentPage = page;
            this.render();
            this.onPageChange(page);
        }
    }

    /**
     * Go to next page
     */
    nextPage() {
        this.goToPage(this.currentPage + 1);
    }

    /**
     * Go to previous page
     */
    prevPage() {
        this.goToPage(this.currentPage - 1);
    }

    /**
     * Change items per page
     * @param {number} itemsPerPage - Items per page
     */
    changeItemsPerPage(itemsPerPage) {
        this.itemsPerPage = parseInt(itemsPerPage);
        this.currentPage = 1; // Reset to first page
        this.render();
        this.onItemsPerPageChange(this.itemsPerPage);
    }

    /**
     * Get items for current page
     * @param {Array} items - All items
     * @returns {Array} Items for current page
     */
    getPageItems(items) {
        const start = (this.currentPage - 1) * this.itemsPerPage;
        const end = start + this.itemsPerPage;
        return items.slice(start, end);
    }

    /**
     * Render pagination controls
     */
    render() {
        if (!this.container) return;

        const totalPages = this.getTotalPages();

        if (totalPages <= 1) {
            this.container.innerHTML = '';
            return;
        }

        let html = '<nav aria-label="Pagination"><ul class="pagination justify-content-center">';

        // First button
        html += `
            <li class="page-item ${this.currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="1">First</a>
            </li>
        `;

        // Previous button
        html += `
            <li class="page-item ${this.currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${this.currentPage - 1}">Previous</a>
            </li>
        `;

        // Page numbers
        const pageNumbers = this.getPageNumbers(totalPages);
        pageNumbers.forEach(pageNum => {
            if (pageNum === '...') {
                html += '<li class="page-item disabled"><span class="page-link">...</span></li>';
            } else {
                html += `
                    <li class="page-item ${pageNum === this.currentPage ? 'active' : ''}">
                        <a class="page-link" href="#" data-page="${pageNum}">${pageNum}</a>
                    </li>
                `;
            }
        });

        // Next button
        html += `
            <li class="page-item ${this.currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${this.currentPage + 1}">Next</a>
            </li>
        `;

        // Last button
        html += `
            <li class="page-item ${this.currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${totalPages}">Last</a>
            </li>
        `;

        html += '</ul></nav>';

        // Items per page selector
        html += this.renderItemsPerPageSelector();

        this.container.innerHTML = html;

        // Attach event listeners
        this.attachEventListeners();
    }

    /**
     * Get page numbers to display
     * @param {number} totalPages - Total pages
     * @returns {Array} Page numbers to display
     */
    getPageNumbers(totalPages) {
        const maxButtons = CONFIG.pagination.maxPageButtons;
        const pages = [];

        if (totalPages <= maxButtons) {
            // Show all pages
            for (let i = 1; i <= totalPages; i++) {
                pages.push(i);
            }
        } else {
            // Show pages with ellipsis
            const halfMax = Math.floor(maxButtons / 2);

            if (this.currentPage <= halfMax + 1) {
                // Near start
                for (let i = 1; i <= maxButtons - 1; i++) {
                    pages.push(i);
                }
                pages.push('...');
                pages.push(totalPages);
            } else if (this.currentPage >= totalPages - halfMax) {
                // Near end
                pages.push(1);
                pages.push('...');
                for (let i = totalPages - (maxButtons - 2); i <= totalPages; i++) {
                    pages.push(i);
                }
            } else {
                // Middle
                pages.push(1);
                pages.push('...');
                for (let i = this.currentPage - 1; i <= this.currentPage + 1; i++) {
                    pages.push(i);
                }
                pages.push('...');
                pages.push(totalPages);
            }
        }

        return pages;
    }

    /**
     * Render items per page selector
     * @returns {string} HTML for selector
     */
    renderItemsPerPageSelector() {
        return `
            <div class="d-flex justify-content-center align-items-center mt-2">
                <label class="me-2 mb-0">Items per page:</label>
                <select class="form-select form-select-sm" style="width: auto;" id="itemsPerPageSelect">
                    ${CONFIG.pagination.options.map(option => `
                        <option value="${option}" ${option === this.itemsPerPage ? 'selected' : ''}>
                            ${option}
                        </option>
                    `).join('')}
                </select>
                <span class="ms-3 text-muted">
                    Showing ${(this.currentPage - 1) * this.itemsPerPage + 1} - 
                    ${Math.min(this.currentPage * this.itemsPerPage, this.totalItems)} 
                    of ${this.totalItems}
                </span>
            </div>
        `;
    }

    /**
     * Attach event listeners to pagination controls
     */
    attachEventListeners() {
        // Page links
        this.container.querySelectorAll('.page-link').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const page = parseInt(e.target.dataset.page);
                if (!isNaN(page)) {
                    this.goToPage(page);
                }
            });
        });

        // Items per page selector
        const selector = document.getElementById('itemsPerPageSelect');
        if (selector) {
            selector.addEventListener('change', (e) => {
                this.changeItemsPerPage(e.target.value);
            });
        }
    }
}

export default Pagination;
