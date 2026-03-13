// ABA Review JavaScript functionality

class ABAReview {
    constructor() {
        this.init();
    }

    init() {
        this.bindEvents();
        this.loadBuildList();
        this.loadRecentReports();
    }

    bindEvents() {
        // Generate report button
        const generateBtn = document.getElementById('generate-report-btn');
        if (generateBtn) {
            generateBtn.addEventListener('click', this.generateReport.bind(this));
        }

        // Build number input - generate on Enter key
        const buildInput = document.getElementById('build-number-input');
        if (buildInput) {
            buildInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.generateReport();
                }
            });
        }

        // Build list item clicks
        const buildsList = document.getElementById('builds-list');
        if (buildsList) {
            buildsList.addEventListener('click', this.handleBuildClick.bind(this));
        }
    }

    async loadBuildList() {
        try {
            const response = await fetch('/aba/review/api/builds/');
            const data = await response.json();
            
            if (data.success) {
                this.renderBuildList(data.builds);
            } else {
                this.showAlert('Error loading builds: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('Error loading builds:', error);
            this.showAlert('Failed to load builds', 'error');
        }
    }

    renderBuildList(builds) {
        const buildsList = document.getElementById('builds-list');
        if (!buildsList) return;

        if (builds.length === 0) {
            buildsList.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-database"></i>
                    <h3>No Builds Available</h3>
                    <p>No builds found in the database.</p>
                </div>
            `;
            return;
        }

        buildsList.innerHTML = builds.map(build => `
            <div class="build-item" data-build="${build}">
                <a href="/aba/review/${build}/" class="build-number">${build}</a>
                <span class="build-date">Click to view report</span>
            </div>
        `).join('');
    }

    handleBuildClick(event) {
        // Handle build selection
        const buildItem = event.target.closest('.build-item');
        if (buildItem) {
            // Remove active class from all items
            document.querySelectorAll('.build-item').forEach(item => {
                item.classList.remove('active');
            });
            
            // Add active class to clicked item
            buildItem.classList.add('active');
            
            // Fill build number input
            const buildNumber = buildItem.dataset.build;
            const buildInput = document.getElementById('build-number-input');
            if (buildInput && !event.target.closest('a')) {
                buildInput.value = buildNumber;
            }
        }
    }

    async generateReport() {
        const buildInput = document.getElementById('build-number-input');
        const generateBtn = document.getElementById('generate-report-btn');
        
        if (!buildInput || !generateBtn) return;

        const buildNumber = buildInput.value.trim();
        if (!buildNumber) {
            this.showAlert('Please enter a build number', 'error');
            buildInput.focus();
            return;
        }

        // Disable button and show loading state
        generateBtn.disabled = true;
        generateBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
        
        // Show loading spinner
        this.showLoading(true);
        
        try {
            // Create AbortController for timeout
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 300000); // 5 minutes timeout
            
            const response = await fetch('/aba/review/api/generate/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({
                    build_number: buildNumber
                }),
                signal: controller.signal
            });

            clearTimeout(timeoutId);
            const data = await response.json();
            
            if (data.success) {
                this.showAlert(
                    `Review generated successfully for build ${buildNumber}! ` +
                    `Accuracy: ${data.summary.accuracy}% ` +
                    `(${data.summary.total_reviewed} tests reviewed)`,
                    'success'
                );
                
                // Redirect to detail page after a short delay
                setTimeout(() => {
                    window.location.href = `/aba/review/${buildNumber}/`;
                }, 2000);
                
            } else {
                this.showAlert('Error: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('Error generating report:', error);
            this.showAlert('Failed to generate report. Please try again.', 'error');
        } finally {
            // Reset button state
            generateBtn.disabled = false;
            generateBtn.innerHTML = '<i class="fas fa-play"></i> Generate';
            this.showLoading(false);
        }
    }

    loadRecentReports() {
        // This would typically load from an API, but for now we'll use the server-rendered data
        // The template already contains the recent reports data
        console.log('Recent reports loaded from server-side rendering');
    }

    showAlert(message, type = 'info') {
        // Remove existing alerts
        const existingAlerts = document.querySelectorAll('.alert');
        existingAlerts.forEach(alert => alert.remove());

        // Create new alert
        const alert = document.createElement('div');
        alert.className = `alert alert-${type} fade-in`;
        alert.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <span>${message}</span>
                <button type="button" class="btn-close" onclick="this.parentElement.parentElement.remove()">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;
        
        // Insert at the top of the container
        const container = document.querySelector('.aba-review-container');
        if (container) {
            container.insertBefore(alert, container.firstChild);
        }

        // Auto-remove after 5 seconds for success messages
        if (type === 'success') {
            setTimeout(() => {
                if (alert.parentElement) {
                    alert.remove();
                }
            }, 5000);
        }
    }

    showLoading(show) {
        const loadingSpinner = document.getElementById('loading-spinner');
        if (loadingSpinner) {
            loadingSpinner.style.display = show ? 'block' : 'none';
        }
    }

    getCsrfToken() {
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]');
        return csrfToken ? csrfToken.value : '';
    }

    // Utility method to format dates
    formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
    }

    // Utility method to format file sizes
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    if (document.querySelector('.aba-review-container')) {
        new ABAReview();
    }
});

// Additional utility functions for ABA Review detail pages
class ABAReviewDetail {
    constructor() {
        this.initDetailPage();
    }

    initDetailPage() {
        this.bindDetailEvents();
        this.initializeDataTables();
        this.initializeCollapsibleSections();
        this.initializeOwnerFilter();
        this.initializeNewFailureHighlighting();
    }

    bindDetailEvents() {
        // Add any detail page specific event handlers here
        const backBtn = document.getElementById('back-to-list-btn');
        if (backBtn) {
            backBtn.addEventListener('click', () => {
                window.location.href = '/aba/review/';
            });
        }

        // Export functionality
        const exportBtn = document.getElementById('export-report-btn');
        if (exportBtn) {
            exportBtn.addEventListener('click', this.exportReport.bind(this));
        }
    }

    initializeDataTables() {
        // Initialize any data tables on the detail page
        const tables = document.querySelectorAll('.data-table');
        tables.forEach(table => {
            // Add sorting, filtering, pagination if needed
            this.makeTableSortable(table);
        });
    }

    initializeCollapsibleSections() {
        const sectionHeaders = document.getElementsByClassName("section-header");
        for (let i = 0; i < sectionHeaders.length; i++) {
            sectionHeaders[i].addEventListener("click", function() {
                const wasCollapsed = this.classList.contains("collapsed");
                this.classList.toggle("collapsed");
                const content = this.nextElementSibling;
                content.classList.toggle("collapsed");
                
                // Track section toggle analytics
                if (window.abaAnalytics) {
                    const sectionTitle = this.querySelector('h2') ? this.querySelector('h2').textContent : 'Unknown Section';
                    const sectionId = content.id || 'unknown-section';
                    const action = wasCollapsed ? 'expand' : 'collapse';
                    window.abaAnalytics.trackSectionToggle(sectionId, sectionTitle, action);
                }
            });
        }
    }

    initializeOwnerFilter() {
        const ownerFilter = document.getElementById('owner-filter');
        if (!ownerFilter) return;
        
        ownerFilter.addEventListener('change', (e) => {
            const selectedOwner = e.target.value;
            this.filterTablesByOwner(selectedOwner);
            
            // Track filter operation analytics
            if (window.abaAnalytics) {
                window.abaAnalytics.trackFilterOperation('owner', selectedOwner, null, {
                    previous_value: e.target.getAttribute('data-previous-value') || 'all'
                });
                e.target.setAttribute('data-previous-value', selectedOwner);
            }
        });
    }

    filterTablesByOwner(selectedOwner) {
        // If showing all owners, use the same logic as clear filter button (page reload)
        if (selectedOwner === 'all') {
            console.log('All owners selected - reloading page to restore original state...');
            try {
                window.location.reload();
                return;
            } catch (error) {
                console.error('Error during page reload:', error);
                // Fallback to restore original structure
                this.restoreOriginalStructure();
                this.updateFilterMessage(selectedOwner);
                return;
            }
        }
        
        // Get all tables in the report
        const tables = document.querySelectorAll('table[id$="-table"]');
        
        tables.forEach((table) => {
            // Add filtering-active class for Bootstrap style preservation
            table.classList.add('filtering-active');
            
            const tbody = table.querySelector('tbody');
            if (!tbody) return;
            
            const rows = Array.from(tbody.querySelectorAll('tr'));
            let visibleCount = 0;
            
            // Group rows by test name (based on first column with rowspan)
            const testGroups = [];
            let currentGroup = [];
            
            rows.forEach((row) => {
                const testNameCell = row.querySelector('td[id]'); // First column with ID
                if (testNameCell) {
                    // This is the start of a new test group
                    if (currentGroup.length > 0) {
                        testGroups.push(currentGroup);
                    }
                    currentGroup = [row];
                } else {
                    // This row belongs to the current test group
                    currentGroup.push(row);
                }
            });
            
            // Add the last group
            if (currentGroup.length > 0) {
                testGroups.push(currentGroup);
            }
            
            // Filter each test group
            testGroups.forEach((group) => {
                if (group.length === 0) return;
                
                const firstRow = group[0];
                const ownerCell = firstRow.querySelector('.owner-cell');
                if (!ownerCell) return;
                
                const ownerName = ownerCell.textContent.trim();
                const shouldShowGroup = (selectedOwner === 'all' || ownerName === selectedOwner);
                
                if (shouldShowGroup) {
                    // Show all rows in this group
                    group.forEach((row) => {
                        row.style.display = '';
                    });
                    
                    // Update rowspan for test name and owner columns
                    const testNameCell = firstRow.querySelector('td[id]');
                    const ownerCell = firstRow.querySelector('.owner-cell');
                    if (testNameCell) testNameCell.setAttribute('rowspan', group.length);
                    if (ownerCell) ownerCell.setAttribute('rowspan', group.length);
                    
                    // Count visible rows
                    visibleCount += group.length;
                    
                    // First ensure all rows have OS/Stats data, then apply merging
                    this.ensureAllRowsHaveOsData(group);
                    this.updateOsStatsRowspan(group);
                    
                    // Highlight rows with "New" failure type
                    this.highlightNewFailures(group);
                } else {
                    // Hide all rows in this group
                    group.forEach((row) => {
                        row.style.display = 'none';
                    });
                }
            });
            
            // Get the section containing this table
            const sectionId = table.id.replace('-table', '-section');
            const section = document.getElementById(sectionId);
            
            if (section) {
                // Update section count and visibility
                const header = section.querySelector('.section-header h2');
                if (header) {
                    const headerText = header.textContent;
                    const baseTitle = headerText.split(' (')[0];
                    header.textContent = baseTitle + ' (' + visibleCount + ')';
                }
                
                // Hide/show entire section based on whether it has visible data
                if (visibleCount === 0) {
                    section.style.display = 'none';
                } else {
                    section.style.display = '';
                    
                    // If section was previously collapsed, keep it collapsed
                    // If it was expanded, keep it expanded
                    const sectionHeader = section.querySelector('.section-header');
                    const sectionContent = section.querySelector('.section-content');
                    
                    if (sectionHeader && sectionContent) {
                        // Maintain current collapsed/expanded state
                        if (sectionHeader.classList.contains('collapsed')) {
                            sectionContent.classList.add('collapsed');
                        } else {
                            sectionContent.classList.remove('collapsed');
                        }
                    }
                }
            }
        });
        
        // Update overall page state message
        this.updateFilterMessage(selectedOwner);
    }

    ensureAllRowsHaveOsData(groupRows) {
        if (groupRows.length === 0) return;

        const visibleRows = groupRows.filter(row => row.style.display !== 'none');
        if (visibleRows.length === 0) return;
        
        // Group visible rows by OS/Stats combination for proper merging
        const mergeGroups = new Map();
        
        visibleRows.forEach((row) => {
            const osValue = row.getAttribute('data-original-os') || 'N/A';
            const statsValue = row.getAttribute('data-original-stats') || 'N/A';
            const mergeKey = `${osValue}-${statsValue}`;
            
            if (!mergeGroups.has(mergeKey)) {
                mergeGroups.set(mergeKey, []);
            }
            mergeGroups.get(mergeKey).push(row);
        });
        
        // Process each merge group to set proper rowspan and visibility
        mergeGroups.forEach((rowsInGroup, mergeKey) => {
            rowsInGroup.forEach((row, rowIndex) => {
                this.updateRowOsStatsDisplay(row, rowIndex, rowsInGroup.length);
            });
        });
    }

    updateRowOsStatsDisplay(row, rowIndex, groupSize) {
        // Find existing OS and Stats cells
        const osCells = row.querySelectorAll('.os-cell, .os-cell-individual');
        const statsCells = row.querySelectorAll('.stats-cell, .stats-cell-individual');
        
        // Update OS cells
        osCells.forEach(osCell => {
            if (rowIndex === 0) {
                // First row in group: set rowspan and make visible
                osCell.setAttribute('rowspan', groupSize);
                osCell.setAttribute('data-original-rowspan', groupSize);
                osCell.style.display = '';
                osCell.className = 'os-cell'; // Ensure proper class
            } else {
                // Subsequent rows: hide OS cell (merged with first row)
                osCell.style.display = 'none';
                osCell.removeAttribute('rowspan');
            }
        });
        
        // Update Stats cells
        statsCells.forEach(statsCell => {
            if (rowIndex === 0) {
                // First row in group: set rowspan and make visible
                statsCell.setAttribute('rowspan', groupSize);
                statsCell.setAttribute('data-original-rowspan', groupSize);
                statsCell.style.display = '';
                statsCell.className = 'stats-cell'; // Ensure proper class
            } else {
                // Subsequent rows: hide Stats cell (merged with first row)
                statsCell.style.display = 'none';
                statsCell.removeAttribute('rowspan');
            }
        });
    }

    updateOsStatsRowspan(groupRows) {
        const visibleRows = groupRows.filter(row => row.style.display !== 'none');
        if (visibleRows.length === 0) return;
        
        // Reset all OS/Stats cells first using new selectors
        visibleRows.forEach(row => {
            const osCells = row.querySelectorAll('.os-cell, .os-cell-individual');
            const statsCells = row.querySelectorAll('.stats-cell, .stats-cell-individual');
            
            osCells.forEach(cell => {
                cell.style.display = '';
                cell.removeAttribute('rowspan');
            });
            statsCells.forEach(cell => {
                cell.style.display = '';
                cell.removeAttribute('rowspan');
            });
        });
        
        // Group consecutive rows by OS/Stats values using data attributes
        let mergeGroups = [];
        let currentGroup = [];
        let currentOs = null;
        let currentStats = null;
        
        visibleRows.forEach((row) => {
            const osValue = row.getAttribute('data-original-os') || 'N/A';
            const statsValue = row.getAttribute('data-original-stats') || 'N/A';
            
            if (currentGroup.length > 0 && osValue === currentOs && statsValue === currentStats) {
                currentGroup.push(row);
            } else {
                if (currentGroup.length > 0) mergeGroups.push(currentGroup);
                currentGroup = [row];
                currentOs = osValue;
                currentStats = statsValue;
            }
        });
        if (currentGroup.length > 0) mergeGroups.push(currentGroup);
        
        // Apply merging using new cell selectors
        mergeGroups.forEach(group => {
            if (group.length > 1) {
                const firstRow = group[0];
                const osCell = firstRow.querySelector('.os-cell, .os-cell-individual');
                const statsCell = firstRow.querySelector('.stats-cell, .stats-cell-individual');
                
                if (osCell) {
                    osCell.setAttribute('rowspan', group.length);
                    osCell.className = 'os-cell'; // Ensure proper merged class
                }
                if (statsCell) {
                    statsCell.setAttribute('rowspan', group.length);
                    statsCell.className = 'stats-cell'; // Ensure proper merged class
                }
                
                // Hide OS/Stats cells in subsequent rows
                for (let i = 1; i < group.length; i++) {
                    const row = group[i];
                    const osCell = row.querySelector('.os-cell, .os-cell-individual');
                    const statsCell = row.querySelector('.stats-cell, .stats-cell-individual');
                    
                    if (osCell) osCell.style.display = 'none';
                    if (statsCell) statsCell.style.display = 'none';
                }
            }
        });
    }

    highlightNewFailures(groupRows) {
        if (groupRows.length === 0) return;
        
        // First, identify which rows have "New" failure type
        const newFailureRows = [];
        const allVisibleRows = groupRows.filter(row => row.style.display !== 'none');
        
        allVisibleRows.forEach((row) => {
            // Look for failure type cell - typically contains "New", "Automation Defect", "Similar", etc.
            const cells = row.querySelectorAll('td');
            let hasNewFailure = false;
            
            for (let i = 0; i < cells.length; i++) {
                const cellText = cells[i].textContent.trim();
                
                // More precise check: ONLY exact "New" matches for failure type
                if (cellText === 'New' || cellText === 'new') {
                    hasNewFailure = true;
                    break;
                }
            }
            
            if (hasNewFailure) {
                newFailureRows.push(row);
            }
        });
        
        const hasAnyNewFailures = newFailureRows.length > 0;
        
        // Apply highlighting to individual rows
        allVisibleRows.forEach((row) => {
            const isNewFailure = newFailureRows.indexOf(row) !== -1;
            
            // First, clear all previous highlighting classes from the entire row
            row.classList.remove('new-failure-highlight');
            const allCells = row.querySelectorAll('td');
            allCells.forEach((cell) => {
                cell.classList.remove('new-failure-highlight');
                cell.classList.remove('exclude-from-highlight');
                // Also clear any forced inline styles
                cell.style.backgroundColor = '';
                cell.style.borderLeft = '';
            });
            
            if (isNewFailure) {
                // For "New" failures, highlight only specific columns instead of entire row
                const cells = row.querySelectorAll('td');
                
                cells.forEach((cell, cellIndex) => {
                    const cellText = cell.textContent.trim();
                    let shouldHighlight = false;
                    
                    // Check if this is the Scenario column
                    if (cell.classList.contains('expandable-cell') || 
                        cell.querySelector('.expand-btn') ||
                        cellText.includes('Show More')) {
                        shouldHighlight = true;
                    }
                    // Check if this is the Failure Type column
                    else if (cellText === 'New' || cellText === 'Similar' || cellText === 'Repeat' || 
                             cellText.includes('Automation Defect') || cellText.includes('Similarity:')) {
                        shouldHighlight = true;
                    }
                    // Check if this is Reference Note column
                    else if (cellText.match(/^(DE|US)\d+/) || 
                             cellText.includes('Failure Location:') ||
                             cellText.includes('Details')) {
                        shouldHighlight = true;
                    }
                    // Check if this is Note Category column
                    else if (cellText.includes('Manual Check') || cellText.includes('Product Defect') || 
                             cellText.includes('Automation') || cellText === 'Others' || cellText === 'Need Manual Check') {
                        shouldHighlight = true;
                    }
                    // Check if this is Note Build column
                    else if (cellIndex === cells.length - 1 || 
                             cellText.match(/^\d+\.\d+\.\d+/) || cellText === 'N/A') {
                        shouldHighlight = true;
                    }
                    
                    if (shouldHighlight) {
                        cell.classList.add('new-failure-highlight');
                    }
                });
            }
        });
        
        // Special handling for test groups with NO new failures at all
        if (!hasAnyNewFailures) {
            allVisibleRows.forEach((row) => {
                const allCells = row.querySelectorAll('td');
                allCells.forEach((cell) => {
                    cell.classList.remove('new-failure-highlight');
                    cell.classList.remove('exclude-from-highlight');
                });
            });
        }
    }

    updateFilterMessage(selectedOwner) {
        // Check if any sections are visible
        const sections = document.querySelectorAll('.collapsible-section');
        let visibleSections = 0;
        let totalResults = 0;
        
        sections.forEach((section) => {
            if (section.style.display !== 'none') {
                visibleSections++;
                const header = section.querySelector('.section-header h2');
                if (header) {
                    const countMatch = header.textContent.match(/\((\d+)\)/);
                    if (countMatch) {
                        totalResults += parseInt(countMatch[1]);
                    }
                }
            }
        });
        
        // Remove any existing filter message
        const existingMessage = document.querySelector('.filter-message');
        if (existingMessage) {
            existingMessage.remove();
        }
        
        // Add filter status message if needed
        if (selectedOwner !== 'all') {
            const filterContainer = document.querySelector('.filter-container');
            if (filterContainer) {
                const messageDiv = document.createElement('div');
                messageDiv.className = 'filter-message';
                
                if (visibleSections === 0) {
                    messageDiv.innerHTML = '<strong>No results found for owner "' + selectedOwner + '"</strong>';
                    messageDiv.style.color = '#f44336';
                } else {
                    messageDiv.innerHTML = 'Showing ' + totalResults + ' result(s) across ' + visibleSections + ' section(s) for owner "' + selectedOwner + '"';
                    messageDiv.style.color = '#1e88e5';
                }
                
                messageDiv.style.marginTop = '10px';
                messageDiv.style.fontSize = '14px';
                messageDiv.style.fontWeight = '500';
                
                filterContainer.appendChild(messageDiv);
            }
        }
    }

    restoreOriginalStructure() {
        // Get all tables and restore their original structure
        const tables = document.querySelectorAll('table[id$="-table"]');
        
        tables.forEach((table) => {
            const tbody = table.querySelector('tbody');
            if (!tbody) return;
            
            const rows = Array.from(tbody.querySelectorAll('tr'));
            
            // Show all rows first
            rows.forEach((row) => {
                row.style.display = '';
                
                // Show all cells that might have been hidden
                const allCells = row.querySelectorAll('td');
                allCells.forEach((cell) => {
                    cell.style.display = '';
                });
            });
            
            // Group rows by test name (using the original grouping logic)
            const testGroups = [];
            let currentGroup = [];
            
            rows.forEach((row) => {
                const testNameCell = row.querySelector('td[id]'); // First column with ID
                if (testNameCell) {
                    // This is the start of a new test group
                    if (currentGroup.length > 0) {
                        testGroups.push(currentGroup);
                    }
                    currentGroup = [row];
                } else {
                    // This row belongs to the current test group
                    currentGroup.push(row);
                }
            });
            
            // Add the last group
            if (currentGroup.length > 0) {
                testGroups.push(currentGroup);
            }
            
            // Restore rowspans for each test group
            testGroups.forEach((group) => {
                if (group.length === 0) return;
                
                const firstRow = group[0];
                
                // Restore test name and owner rowspans
                const testNameCell = firstRow.querySelector('td[id]');
                const ownerCell = firstRow.querySelector('.owner-cell');
                if (testNameCell) testNameCell.setAttribute('rowspan', group.length);
                if (ownerCell) ownerCell.setAttribute('rowspan', group.length);
                
                // Restore original OS/Stats structure within the group
                this.restoreOsStatsRowspanAdvanced(group);
                
                // Apply highlighting for new failures
                this.highlightNewFailures(group);
            });
        });
        
        // Restore original section counts
        const sections = document.querySelectorAll('.collapsible-section');
        sections.forEach((section) => {
            const table = section.querySelector('table[id$="-table"]');
            if (!table) return;
            
            const tbody = table.querySelector('tbody');
            if (!tbody) return;
            
            const totalRows = tbody.querySelectorAll('tr').length;
            const header = section.querySelector('.section-header h2');
            if (header) {
                const headerText = header.textContent;
                const baseTitle = headerText.split(' (')[0];
                header.textContent = baseTitle + ' (' + totalRows + ')';
            }
        });
    }

    restoreOsStatsRowspanAdvanced(groupRows) {
        // First, ensure all rows have the right number of cells (9 columns total)
        groupRows.forEach((row) => {
            const cells = row.querySelectorAll('td');
            const cellCount = cells.length;
            
            // If a row has fewer cells than expected, we need to reconstruct missing OS/Stats cells
            if (cellCount < 9) {
                // Find the position where OS/Stats cells should be inserted (after owner, before scenario)
                const ownerCell = row.querySelector('.owner-cell');
                const scenarioCell = row.querySelector('.expandable-cell');
                
                if (!ownerCell && scenarioCell) {
                    // This row doesn't have owner cell (not first in group), insert OS/Stats before scenario
                    const osCell = document.createElement('td');
                    const statsCell = document.createElement('td');
                    
                    // Get OS/Stats values from first row in group that has them
                    const firstRowInGroup = groupRows[0];
                    const firstOsCell = firstRowInGroup.querySelector('td:nth-child(3)');
                    const firstStatsCell = firstRowInGroup.querySelector('td:nth-child(4)');
                    
                    if (firstOsCell && firstStatsCell) {
                        osCell.innerHTML = firstOsCell.innerHTML;
                        statsCell.innerHTML = firstStatsCell.innerHTML;
                    } else {
                        osCell.innerHTML = 'N/A';
                        statsCell.innerHTML = 'N/A';
                    }
                    
                    // Insert before scenario cell
                    scenarioCell.parentNode.insertBefore(osCell, scenarioCell);
                    scenarioCell.parentNode.insertBefore(statsCell, scenarioCell);
                }
            }
            
            // Make all OS/Stats cells visible and reset rowspan
            const osCells = row.querySelectorAll('td:nth-child(3)');
            const statsCells = row.querySelectorAll('td:nth-child(4)');
            osCells.forEach((cell) => {
                cell.style.display = '';
                cell.setAttribute('rowspan', '1');
            });
            statsCells.forEach((cell) => {
                cell.style.display = '';
                cell.setAttribute('rowspan', '1');
            });
        });
        
        // Now apply the original rowspan logic
        const osStatsGroups = [];
        let currentGroup = [];
        let currentOs = null;
        let currentStats = null;
        
        groupRows.forEach((row) => {
            const osCell = row.querySelector('td:nth-child(3)');
            const statsCell = row.querySelector('td:nth-child(4)');
            
            if (osCell && statsCell) {
                const osText = osCell.textContent.trim();
                const statsText = statsCell.textContent.trim();
                
                if (osText === currentOs && statsText === currentStats && currentGroup.length > 0) {
                    // Same OS/Stats as previous row
                    currentGroup.push(row);
                } else {
                    // Different OS/Stats, start new group
                    if (currentGroup.length > 0) {
                        osStatsGroups.push(currentGroup);
                    }
                    currentGroup = [row];
                    currentOs = osText;
                    currentStats = statsText;
                }
            }
        });
        
        // Add the last group
        if (currentGroup.length > 0) {
            osStatsGroups.push(currentGroup);
        }
        
        // Apply original rowspans and hide duplicate cells
        osStatsGroups.forEach((group) => {
            if (group.length > 1) {
                const firstRow = group[0];
                const firstOsCell = firstRow.querySelector('td:nth-child(3)');
                const firstStatsCell = firstRow.querySelector('td:nth-child(4)');
                
                if (firstOsCell) firstOsCell.setAttribute('rowspan', group.length);
                if (firstStatsCell) firstStatsCell.setAttribute('rowspan', group.length);
                
                // Hide OS/Stats cells in subsequent rows
                for (let i = 1; i < group.length; i++) {
                    const row = group[i];
                    const osCell = row.querySelector('td:nth-child(3)');
                    const statsCell = row.querySelector('td:nth-child(4)');
                    if (osCell) osCell.style.display = 'none';
                    if (statsCell) statsCell.style.display = 'none';
                }
            }
        });
    }

    initializeNewFailureHighlighting() {
        // Get all tables and apply highlighting on initial load
        const tables = document.querySelectorAll('table[id$="-table"]');
        
        tables.forEach((table) => {
            const tbody = table.querySelector('tbody');
            if (!tbody) return;
            
            const rows = Array.from(tbody.querySelectorAll('tr'));
            
            // Group rows by test name and apply highlighting
            const testGroups = [];
            let currentGroup = [];
            
            rows.forEach((row) => {
                const testNameCell = row.querySelector('td[id]'); // First column with ID
                if (testNameCell) {
                    // This is the start of a new test group
                    if (currentGroup.length > 0) {
                        testGroups.push(currentGroup);
                    }
                    currentGroup = [row];
                } else {
                    // This row belongs to the current test group
                    currentGroup.push(row);
                }
            });
            
            // Add the last group
            if (currentGroup.length > 0) {
                testGroups.push(currentGroup);
            }
            
            testGroups.forEach((group) => {
                this.highlightNewFailures(group);
            });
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
        // Implement report export functionality
        window.print();
    }
}

// Initialize detail page functionality
document.addEventListener('DOMContentLoaded', function() {
    if (document.querySelector('.aba-review-detail-container')) {
        new ABAReviewDetail();
    }
});