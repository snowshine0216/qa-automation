/**
 * ABA Review Detail Page
 * Handles review detail page functionality
 */

import { initializeSectionToggle } from '../report/components/section-toggle.js';
import { initializeOwnerFilter, clearOwnerFilter } from '../report/components/owner-filter.js';
import { initializeNewFailureHighlighting } from '../report/components/failure-highlight.js';

class ABAReviewDetail {
    constructor() {
        this.initDetailPage();
    }

    initDetailPage() {
        this.bindDetailEvents();
        this.initializeComponents();
    }

    bindDetailEvents() {
        // Back to list button
        const backBtn = document.getElementById('back-to-list-btn');
        if (backBtn) {
            backBtn.addEventListener('click', () => {
                window.location.href = '/aba/review/';
            });
        }

        // Export functionality
        const exportBtn = document.getElementById('export-report-btn');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.exportReport());
        }
    }

    initializeComponents() {
        // Initialize collapsible sections
        initializeSectionToggle();
        
        // Initialize owner filter
        initializeOwnerFilter();
        
        // Initialize new failure highlighting
        initializeNewFailureHighlighting();
        
        // Initialize sortable tables
        const tables = document.querySelectorAll('.data-table');
        tables.forEach(table => {
            this.makeTableSortable(table);
        });
    }

    makeTableSortable(table) {
        const headers = table.querySelectorAll('th');
        headers.forEach((header, index) => {
            header.style.cursor = 'pointer';
            header.addEventListener('click', () => {
                this.sortTable(table, index);
            });
        });
    }

    sortTable(table, columnIndex) {
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));
        const isNumeric = this.isNumericColumn(rows, columnIndex);
        
        rows.sort((a, b) => {
            const aVal = a.cells[columnIndex].textContent.trim();
            const bVal = b.cells[columnIndex].textContent.trim();
            
            if (isNumeric) {
                return parseFloat(aVal) - parseFloat(bVal);
            } else {
                return aVal.localeCompare(bVal);
            }
        });
        
        rows.forEach(row => tbody.appendChild(row));
    }

    isNumericColumn(rows, columnIndex) {
        for (let i = 0; i < Math.min(3, rows.length); i++) {
            const cellText = rows[i].cells[columnIndex].textContent.trim();
            if (cellText && isNaN(parseFloat(cellText))) {
                return false;
            }
        }
        return true;
    }

    exportReport() {
        window.print();
    }
}

// Initialize detail page functionality
document.addEventListener('DOMContentLoaded', function() {
    if (document.querySelector('.aba-review-detail-container')) {
        new ABAReviewDetail();
    }
});

