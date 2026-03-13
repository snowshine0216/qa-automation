/**
 * ABA Table Utilities
 * Table manipulation utilities for ABA reports
 */

/**
 * Restore original table structure after filtering
 */
export function restoreOriginalStructure() {
    // Get all tables and restore their original structure
    var tables = document.querySelectorAll('table[id$="-table"]');

    tables.forEach(function(table) {
        var tbody = table.querySelector('tbody');
        if (!tbody) return;

        var rows = Array.from(tbody.querySelectorAll('tr'));

        // Show all rows first
        rows.forEach(function(row) {
            row.style.display = '';

            // Show all cells that might have been hidden
            var allCells = row.querySelectorAll('td');
            allCells.forEach(function(cell) {
                cell.style.display = '';
            });
        });

        // Group rows by test name (using the original grouping logic)
        var testGroups = [];
        var currentGroup = [];

        rows.forEach(function(row, index) {
            var testNameCell = row.querySelector('td[id]'); // First column with ID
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
        testGroups.forEach(function(group) {
            if (group.length === 0) return;

            var firstRow = group[0];

            // Restore test name and owner rowspans
            var testNameCell = firstRow.querySelector('td[id]');
            var ownerCell = firstRow.querySelector('.owner-cell');
            if (testNameCell) testNameCell.setAttribute('rowspan', group.length);
            if (ownerCell) ownerCell.setAttribute('rowspan', group.length);

            // Restore original OS/Stats structure within the group
            restoreOsStatsRowspanAdvanced(group);

            // Apply highlighting for new failures
            applyNewFailureHighlighting(group);
        });
    });

    // Restore original section counts
    var sections = document.querySelectorAll('.collapsible-section');
    sections.forEach(function(section) {
        var table = section.querySelector('table[id$="-table"]');
        if (!table) return;

        var tbody = table.querySelector('tbody');
        if (!tbody) return;

        var totalRows = tbody.querySelectorAll('tr').length;
        var header = section.querySelector('.section-header h2');
        if (header) {
            var headerText = header.textContent;
            var baseTitle = headerText.split(' (')[0];
            header.textContent = baseTitle + ' (' + totalRows + ')';
        }
    });
}

/**
 * Restore OS/Stats rowspan in advanced mode
 * @param {Array} groupRows - Group of rows to restore
 */
function restoreOsStatsRowspanAdvanced(groupRows) {
    // First, ensure all rows have the right number of cells (9 columns total)
    groupRows.forEach(function(row) {
        var cells = row.querySelectorAll('td');
        var cellCount = cells.length;

        // If a row has fewer cells than expected, we need to reconstruct missing OS/Stats cells
        if (cellCount < 9) {
            // Find the position where OS/Stats cells should be inserted (after owner, before scenario)
            var ownerCell = row.querySelector('.owner-cell');
            var scenarioCell = row.querySelector('.expandable-cell');

            if (!ownerCell && scenarioCell) {
                // This row doesn't have owner cell (not first in group), insert OS/Stats before scenario
                var osCell = document.createElement('td');
                var statsCell = document.createElement('td');

                // Get OS/Stats values from first row in group that has them
                var firstRowInGroup = groupRows[0];
                var firstOsCell = firstRowInGroup.querySelector('td:nth-child(3)');
                var firstStatsCell = firstRowInGroup.querySelector('td:nth-child(4)');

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
        var osCells = row.querySelectorAll('td:nth-child(3)');
        var statsCells = row.querySelectorAll('td:nth-child(4)');
        osCells.forEach(function(cell) {
            cell.style.display = '';
            cell.setAttribute('rowspan', '1');
        });
        statsCells.forEach(function(cell) {
            cell.style.display = '';
            cell.setAttribute('rowspan', '1');
        });
    });

    // Now apply the original rowspan logic
    var osStatsGroups = [];
    var currentGroup = [];
    var currentOs = null;
    var currentStats = null;

    groupRows.forEach(function(row, index) {
        var osCell = row.querySelector('td:nth-child(3)');
        var statsCell = row.querySelector('td:nth-child(4)');

        if (osCell && statsCell) {
            var osText = osCell.textContent.trim();
            var statsText = statsCell.textContent.trim();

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
    osStatsGroups.forEach(function(group) {
        if (group.length > 1) {
            var firstRow = group[0];
            var firstOsCell = firstRow.querySelector('td:nth-child(3)');
            var firstStatsCell = firstRow.querySelector('td:nth-child(4)');

            if (firstOsCell) firstOsCell.setAttribute('rowspan', group.length);
            if (firstStatsCell) firstStatsCell.setAttribute('rowspan', group.length);

            // Hide OS/Stats cells in subsequent rows
            for (var i = 1; i < group.length; i++) {
                var row = group[i];
                var osCell = row.querySelector('td:nth-child(3)');
                var statsCell = row.querySelector('td:nth-child(4)');
                if (osCell) osCell.style.display = 'none';
                if (statsCell) statsCell.style.display = 'none';
            }
        }
    });
}

/**
 * Apply new failure highlighting to a group of rows
 * @param {Array} groupRows - Group of rows to highlight
 */
function applyNewFailureHighlighting(groupRows) {
    if (groupRows.length === 0) return;

    // First, identify which rows have "New" failure type
    var newFailureRows = [];
    var allVisibleRows = groupRows.filter(function(row) {
        return row.style.display !== 'none';
    });

    allVisibleRows.forEach(function(row) {
        // Look for failure type cell - typically contains "New", "Automation Defect", "Similar", etc.
        var cells = row.querySelectorAll('td');
        var hasNewFailure = false;

        for (var i = 0; i < cells.length; i++) {
            var cellText = cells[i].textContent.trim();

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

    var hasAnyNewFailures = newFailureRows.length > 0;

    // Apply highlighting to individual rows
    allVisibleRows.forEach(function(row) {
        var isNewFailure = newFailureRows.indexOf(row) !== -1;

        // First, clear all previous highlighting classes from the entire row
        row.classList.remove('new-failure-highlight');
        var allCells = row.querySelectorAll('td');
        allCells.forEach(function(cell) {
            cell.classList.remove('new-failure-highlight');
            cell.classList.remove('exclude-from-highlight');
            // Also clear any forced inline styles
            cell.style.backgroundColor = '';
            cell.style.borderLeft = '';
        });

        if (isNewFailure) {
            // For "New" failures, highlight only specific columns instead of entire row
            var cells = row.querySelectorAll('td');

            cells.forEach(function(cell, cellIndex) {
                var cellText = cell.textContent.trim();
                var shouldHighlight = false;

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
        allVisibleRows.forEach(function(row) {
            var allCells = row.querySelectorAll('td');
            allCells.forEach(function(cell) {
                cell.classList.remove('new-failure-highlight');
                cell.classList.remove('exclude-from-highlight');
            });
        });
    }
}