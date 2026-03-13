/**
 * Results Display Component
 * Shows operation results with statistics
 */

class ResultsDisplay {
    constructor() {
        this.resultsCard = document.getElementById('resultsCard');
        this.resultsContent = document.getElementById('resultsContent');
    }

    /**
     * Show results card with statistics
     * @param {Object} results - Results data
     * @param {number} results.total_processed - Total items processed
     * @param {number} results.successful_links - Successful links
     * @param {number} results.failed_links - Failed links
     */
    show(results) {
        if (!this.resultsCard || !this.resultsContent) return;

        const html = this.createResultsHTML(results);
        this.resultsContent.innerHTML = html;
        this.resultsCard.style.display = 'block';
    }

    /**
     * Hide results card
     */
    hide() {
        if (this.resultsCard) {
            this.resultsCard.style.display = 'none';
        }
    }

    /**
     * Create results HTML
     * @param {Object} results - Results data
     * @returns {string} HTML string
     */
    createResultsHTML(results) {
        return `
            <div class="alert alert-success">
                <h6>Operation Completed!</h6>
            </div>
            
            <div class="row mb-3">
                <div class="col-md-4">
                    <div class="card bg-primary text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.total_processed || 0}</div>
                            <small>Total Processed</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card bg-success text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.successful_links || 0}</div>
                            <small>Successful Links</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card bg-danger text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.failed_links || 0}</div>
                            <small>Failed Links</small>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
}

export default ResultsDisplay;
