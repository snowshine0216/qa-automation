/**
 * Tanzu Auto-Renewal Main Entry Point
 * Initializes all components when DOM is ready
 */
import { RegistrationForm } from './components/registration-form.js';
import { RegistrationsTable } from './components/registrations-table.js';
import { HistoryModal } from './components/history-modal.js';

class TanzuRenewalApp {
    constructor() {
        this.registrationForm = null;
        this.registrationsTable = null;
        this.historyModal = null;
    }

    /**
     * Initialize the application
     */
    init() {
        console.log('[TanzuRenewal] Initializing...');
        
        // Initialize registrations table first
        this.registrationsTable = new RegistrationsTable('registrationsTableBody');
        
        // Initialize registration form with callback to refresh table
        this.registrationForm = new RegistrationForm('registrationForm', () => {
            // Refresh table after successful registration
            this.registrationsTable.loadRegistrations();
        });
        
        // Initialize history modal
        this.historyModal = new HistoryModal('historyModal');
        
        // Load initial data
        this.registrationsTable.loadRegistrations();
        
        console.log('[TanzuRenewal] Initialization complete');
    }
}

// Initialize when DOM is ready
function initApp() {
    const app = new TanzuRenewalApp();
    app.init();
    
    // Expose for debugging in development
    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
        window.tanzuRenewalApp = app;
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
} else {
    // DOM already ready
    initApp();
}
