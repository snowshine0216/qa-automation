/**
 * Section Toggle Component
 * Handles collapsible section functionality
 */

/**
 * Initialize collapsible sections
 */
export function initializeSectionToggle() {
    const sectionHeaders = document.getElementsByClassName("section-header");
    
    for (let i = 0; i < sectionHeaders.length; i++) {
        sectionHeaders[i].addEventListener("click", function() {
            const wasCollapsed = this.classList.contains("collapsed");
            this.classList.toggle("collapsed");
            const content = this.nextElementSibling;
            content.classList.toggle("collapsed");
            
            // Track section toggle analytics
            if (window.abaAnalytics) {
                const sectionTitle = this.querySelector('h2') ? 
                    this.querySelector('h2').textContent : 'Unknown Section';
                const sectionId = content.id || 'unknown-section';
                const action = wasCollapsed ? 'expand' : 'collapse';
                window.abaAnalytics.trackSectionToggle(sectionId, sectionTitle, action);
            }
        });
    }
}

