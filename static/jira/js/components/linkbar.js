/**
 * Linkbar Component
 * Multi-select linkbar with search functionality
 */

import { debounce, filterBySearch } from '../utils/helpers.js';
import CONFIG from '../config.js';

export class Linkbar {
    constructor(options = {}) {
        this.linkbarId = options.linkbarId;
        this.searchId = options.searchId;
        this.summaryId = options.summaryId;
        this.items = options.items || [];
        this.selectedItems = new Set();
        this.onSelectionChange = options.onSelectionChange || (() => { });

        this.linkbar = document.getElementById(this.linkbarId);
        this.searchInput = document.getElementById(this.searchId);
        this.summary = document.getElementById(this.summaryId);

        this.init();
    }

    /**
     * Initialize linkbar
     */
    init() {
        if (!this.linkbar) {
            console.error(`Linkbar element not found: ${this.linkbarId}`);
            return;
        }

        this.render();
        this.setupSearch();
    }

    /**
     * Set items
     * @param {Array} items - Items to display
     */
    setItems(items) {
        this.items = items;
        this.render();
    }

    /**
     * Render linkbar items
     */
    render() {
        if (!this.linkbar) return;

        const html = this.items.map(item => this.createItemHTML(item)).join('');
        this.linkbar.innerHTML = html;

        // Attach click handlers
        this.linkbar.querySelectorAll('.linkbar-item').forEach(itemEl => {
            itemEl.addEventListener('click', () => this.toggleItem(itemEl));
        });

        this.updateSummary();
    }

    /**
     * Create HTML for single item
     * @param {Object} item - Item data
     * @returns {string} HTML
     */
    createItemHTML(item) {
        const itemValue = item.id || item.name;
        const isSelected = this.selectedItems.has(itemValue);
        const selectedClass = isSelected ? 'selected' : '';

        // Use data-value for consistency with filter loading
        return `
            <div class="linkbar-item ${selectedClass}" data-id="${itemValue}" data-value="${item.name || item.label || itemValue}">
                ${item.name || item.label || item.id}
            </div>
        `;
    }

    /**
     * Toggle item selection
     * @param {HTMLElement} itemEl - Item element
     */
    toggleItem(itemEl) {
        const itemId = itemEl.dataset.id;

        if (this.selectedItems.has(itemId)) {
            this.selectedItems.delete(itemId);
            itemEl.classList.remove('selected');
        } else {
            this.selectedItems.add(itemId);
            itemEl.classList.add('selected');
        }

        this.updateSummary();
        this.onSelectionChange(Array.from(this.selectedItems));
    }

    /**
     * Setup search functionality
     */
    setupSearch() {
        if (!this.searchInput) return;

        const debouncedSearch = debounce((term) => {
            this.filterItems(term);
        }, CONFIG.ui.searchDebounceDelay);

        this.searchInput.addEventListener('input', (e) => {
            debouncedSearch(e.target.value);
        });
    }

    /**
     * Filter items by search term
     * @param {string} searchTerm - Search term
     */
    filterItems(searchTerm) {
        if (!this.linkbar) return;

        const items = this.linkbar.querySelectorAll('.linkbar-item');
        const term = searchTerm.toLowerCase();

        items.forEach(item => {
            const text = item.textContent.toLowerCase();
            item.style.display = text.includes(term) ? '' : 'none';
        });
    }

    /**
     * Update summary display with item names (not IDs)
     */
    updateSummary() {
        if (!this.summary) return;

        const count = this.selectedItems.size;

        if (count === 0) {
            this.summary.innerHTML = `<span class="text-muted">${CONFIG.messages.noSprintsSelected || 'No items selected'}</span>`;
        } else {
            // Get the display names for selected items by looking up in items array
            const selectedNames = Array.from(this.selectedItems).map(id => {
                const item = this.items.find(i => (i.id || i.name) === id);
                return item ? (item.name || item.label || id) : id;
            });

            // Display as badges for better visual appearance
            const displayNames = selectedNames.slice(0, 5);
            const remainingCount = selectedNames.length - 5;
            
            const badgesHtml = displayNames.map(name => 
                `<span class="badge bg-primary me-1 mb-1">${this.escapeHtml(name)}</span>`
            ).join('');
            
            const moreHtml = remainingCount > 0 
                ? `<span class="badge bg-secondary me-1 mb-1">+${remainingCount} more</span>`
                : '';

            this.summary.innerHTML = badgesHtml + moreHtml;
        }
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Get selected items (IDs)
     * @returns {Array} Selected item IDs
     */
    getSelected() {
        return Array.from(this.selectedItems);
    }

    /**
     * Get selected item names (for API calls that need names instead of IDs)
     * @returns {Array} Selected item names
     */
    getSelectedNames() {
        return Array.from(this.selectedItems).map(id => {
            const item = this.items.find(i => (i.id || i.name) === id);
            return item ? (item.name || item.label || id) : id;
        });
    }

    /**
     * Clear selection
     */
    clearSelection() {
        this.selectedItems.clear();
        this.render();
        // Trigger callback with empty selection
        this.onSelectionChange([]);
    }

    /**
     * Select items by id or name
     * Matches against both item.id and item.name for flexibility
     * @param {Array} itemValues - Item IDs or names to select
     */
    selectItems(itemValues) {
        // Create a Set of values to match (normalized to handle case sensitivity)
        const valuesToMatch = new Set(itemValues.map(v => String(v).toLowerCase()));
        
        // Find matching items and use their actual ids
        const matchedIds = [];
        this.items.forEach(item => {
            const itemId = item.id || item.name;
            const itemName = item.name || item.label || item.id;
            
            // Check if any of the values match either id or name
            if (valuesToMatch.has(String(itemId).toLowerCase()) || 
                valuesToMatch.has(String(itemName).toLowerCase())) {
                matchedIds.push(itemId);
            }
        });
        
        this.selectedItems = new Set(matchedIds);
        this.render();
        
        // Trigger callback with new selection
        this.onSelectionChange(Array.from(this.selectedItems));
    }
}

export default Linkbar;
