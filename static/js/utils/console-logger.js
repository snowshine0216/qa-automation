/**
 * Console Logger
 * Utility for logging messages to a console-like UI element
 */

export class ConsoleLogger {
    constructor(consoleId) {
        this.console = document.getElementById(consoleId);
        this.maxEntries = 100;
    }

    log(message, type = 'info') {
        if (!this.console) return;

        const entry = document.createElement('div');
        entry.className = `console-entry console-${type}`;

        const timestamp = new Date().toLocaleTimeString();
        entry.innerHTML = `
            <span class="console-timestamp">[${timestamp}]</span>
            <span class="console-message">${this.escapeHtml(message)}</span>
        `;

        this.console.appendChild(entry);
        this.console.scrollTop = this.console.scrollHeight;

        // Limit entries
        this.limitEntries();
    }

    success(message) {
        this.log(message, 'success');
    }

    error(message) {
        this.log(message, 'error');
    }

    warning(message) {
        this.log(message, 'warning');
    }

    info(message) {
        this.log(message, 'info');
    }

    clear() {
        if (this.console) {
            this.console.innerHTML = '';
        }
    }

    limitEntries() {
        const entries = this.console.querySelectorAll('.console-entry');
        if (entries.length > this.maxEntries) {
            const toRemove = entries.length - this.maxEntries;
            for (let i = 0; i < toRemove; i++) {
                entries[i].remove();
            }
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}
