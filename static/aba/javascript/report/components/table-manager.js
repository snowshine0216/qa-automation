/**
 * Table Manager Component
 * Manages table row operations and OS/Stats column merging
 */

/**
 * Ensure all rows have OS/Stats data
 * @param {Array} groupRows - Group of table rows
 */
export function ensureAllRowsHaveOsData(groupRows) {
    if (groupRows.length === 0) return;

    const visibleRows = groupRows.filter(row => row.style.display !== 'none');
    if (visibleRows.length === 0) return;
    
    // Group visible rows by OS/Stats combination
    const mergeGroups = new Map();
    
    visibleRows.forEach((row, index) => {
        const osValue = row.getAttribute('data-original-os') || 'N/A';
        const statsValue = row.getAttribute('data-original-stats') || 'N/A';
        const mergeKey = `${osValue}-${statsValue}`;
        
        if (!mergeGroups.has(mergeKey)) {
            mergeGroups.set(mergeKey, []);
        }
        mergeGroups.get(mergeKey).push(row);
    });
    
    // Process each merge group
    mergeGroups.forEach((rowsInGroup, mergeKey) => {
        rowsInGroup.forEach((row, rowIndex) => {
            updateRowOsStatsDisplay(row, rowIndex, rowsInGroup.length);
        });
    });
}

/**
 * Update row OS/Stats display
 * @param {HTMLElement} row - Table row
 * @param {number} rowIndex - Row index in group
 * @param {number} groupSize - Size of the group
 */
function updateRowOsStatsDisplay(row, rowIndex, groupSize) {
    const osCells = row.querySelectorAll('.os-cell, .os-cell-individual');
    const statsCells = row.querySelectorAll('.stats-cell, .stats-cell-individual');
    
    // Update OS cells
    osCells.forEach(osCell => {
        if (rowIndex === 0) {
            osCell.setAttribute('rowspan', groupSize);
            osCell.setAttribute('data-original-rowspan', groupSize);
            osCell.style.display = '';
            osCell.className = 'os-cell';
        } else {
            osCell.style.display = 'none';
            osCell.removeAttribute('rowspan');
        }
    });
    
    // Update Stats cells
    statsCells.forEach(statsCell => {
        if (rowIndex === 0) {
            statsCell.setAttribute('rowspan', groupSize);
            statsCell.setAttribute('data-original-rowspan', groupSize);
            statsCell.style.display = '';
            statsCell.className = 'stats-cell';
        } else {
            statsCell.style.display = 'none';
            statsCell.removeAttribute('rowspan');
        }
    });
}

/**
 * Update OS/Stats rowspan for grouped rows
 * @param {Array} groupRows - Group of table rows
 */
export function updateOsStatsRowspan(groupRows) {
    const visibleRows = groupRows.filter(row => row.style.display !== 'none');
    if (visibleRows.length === 0) return;
    
    // Reset all OS/Stats cells first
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
    
    // Group consecutive rows by OS/Stats values
    const mergeGroups = groupConsecutiveRowsByOsStats(visibleRows);
    
    // Apply merging
    mergeGroups.forEach(group => {
        if (group.length > 1) {
            const firstRow = group[0];
            const osCell = firstRow.querySelector('.os-cell, .os-cell-individual');
            const statsCell = firstRow.querySelector('.stats-cell, .stats-cell-individual');
            
            if (osCell) {
                osCell.setAttribute('rowspan', group.length);
                osCell.className = 'os-cell';
            }
            if (statsCell) {
                statsCell.setAttribute('rowspan', group.length);
                statsCell.className = 'stats-cell';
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

/**
 * Group consecutive rows by OS/Stats values
 * @param {Array} visibleRows - Visible table rows
 * @returns {Array} Merge groups
 */
function groupConsecutiveRowsByOsStats(visibleRows) {
    const mergeGroups = [];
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
    
    return mergeGroups;
}

/**
 * Initialize OS/Stats column merging on page load
 */
export function initializeOsStatsColumnMerging() {
    console.log('=== Initializing OS/Stats Column Merging ===');
    
    const tables = document.querySelectorAll('table[id$="-table"]');
    
    tables.forEach(function(table) {
        const tbody = table.querySelector('tbody');
        if (!tbody) return;
        
        const rows = Array.from(tbody.querySelectorAll('tr'));
        
        // Group rows by test name
        const testGroups = [];
        let currentGroup = [];
        
        rows.forEach(function(row) {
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
        
        // Apply OS/Stats merging to each test group
        testGroups.forEach(function(group) {
            if (group.length > 0) {
                updateOsStatsRowspan(group);
            }
        });
    });
    
    console.log('=== OS/Stats Column Merging Complete ===');
}

