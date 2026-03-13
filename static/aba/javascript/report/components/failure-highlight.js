/**
 * Failure Highlight Component
 * Handles highlighting of new failures in tables
 */

/**
 * Highlight new failures in test group
 * @param {Array} groupRows - Group of table rows
 */
export function highlightNewFailures(groupRows) {
    if (groupRows.length === 0) return;
    
    // Identify rows with "New" failure type
    const newFailureRows = [];
    const allVisibleRows = groupRows.filter(row => row.style.display !== 'none');
    
    allVisibleRows.forEach((row) => {
        const cells = row.querySelectorAll('td');
        let hasNewFailure = false;
        
        for (let i = 0; i < cells.length; i++) {
            const cellText = cells[i].textContent.trim();
            
            // Check for exact "New" matches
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
        
        // Clear previous highlighting
        row.classList.remove('new-failure-highlight');
        const allCells = row.querySelectorAll('td');
        allCells.forEach((cell) => {
            cell.classList.remove('new-failure-highlight');
            cell.classList.remove('exclude-from-highlight');
            cell.style.backgroundColor = '';
            cell.style.borderLeft = '';
        });
        
        if (isNewFailure) {
            highlightNewFailureRow(row);
        }
    });
    
    // Remove highlighting if no new failures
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

/**
 * Highlight specific columns in a new failure row
 * @param {HTMLElement} row - Table row
 */
function highlightNewFailureRow(row) {
    const cells = row.querySelectorAll('td');
    
    cells.forEach((cell, cellIndex) => {
        const cellText = cell.textContent.trim();
        
        if (shouldHighlightCell(cell, cellText, cellIndex, cells.length)) {
            cell.classList.add('new-failure-highlight');
        }
    });
}

/**
 * Determine if a cell should be highlighted
 * @param {HTMLElement} cell - Table cell
 * @param {string} cellText - Cell text content
 * @param {number} cellIndex - Cell index
 * @param {number} totalCells - Total number of cells
 * @returns {boolean} Should highlight
 */
function shouldHighlightCell(cell, cellText, cellIndex, totalCells) {
    // Scenario column
    if (cell.classList.contains('expandable-cell') || 
        cell.querySelector('.expand-btn') ||
        cellText.includes('Show More')) {
        return true;
    }
    
    // Failure Type column
    if (cellText === 'New' || cellText === 'Similar' || cellText === 'Repeat' || 
        cellText.includes('Automation Defect') || cellText.includes('Similarity:')) {
        return true;
    }
    
    // Reference Note column
    if (cellText.match(/^(DE|US)\d+/) || 
        cellText.includes('Failure Location:') ||
        cellText.includes('Details')) {
        return true;
    }
    
    // Note Category column
    if (cellText.includes('Manual Check') || cellText.includes('Product Defect') || 
        cellText.includes('Automation') || cellText === 'Others' || 
        cellText === 'Need Manual Check') {
        return true;
    }
    
    // Note Build column (last column)
    if (cellIndex === totalCells - 1 || 
        cellText.match(/^\d+\.\d+\.\d+/) || cellText === 'N/A') {
        return true;
    }
    
    return false;
}

/**
 * Initialize new failure highlighting on page load
 */
export function initializeNewFailureHighlighting() {
    const tables = document.querySelectorAll('table[id$="-table"]');
    
    tables.forEach((table) => {
        const tbody = table.querySelector('tbody');
        if (!tbody) return;
        
        const rows = Array.from(tbody.querySelectorAll('tr'));
        
        // Group rows by test name
        const testGroups = [];
        let currentGroup = [];
        
        rows.forEach((row) => {
            const testNameCell = row.querySelector('td[id]');
            if (testNameCell) {
                if (currentGroup.length > 0) {
                    testGroups.push(currentGroup);
                }
                currentGroup = [row];
            } else {
                currentGroup.push(row);
            }
        });
        
        if (currentGroup.length > 0) {
            testGroups.push(currentGroup);
        }
        
        // Apply highlighting to each test group
        testGroups.forEach((group) => {
            highlightNewFailures(group);
        });
    });
}

