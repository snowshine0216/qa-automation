/**
 * Table Filter Component
 * Handles table filtering by owner and other criteria
 */

import { restoreOriginalStructure } from '../../utils/table-utils.js';
import { ensureAllRowsHaveOsData, updateOsStatsRowspan } from './table-manager.js';
import { highlightNewFailures } from './failure-highlight.js';

/**
 * Filter tables by owner
 * @param {string} selectedOwner - Owner to filter by
 */
export function filterTablesByOwner(selectedOwner) {
    // If showing all owners, reload page to restore original state
    if (selectedOwner === 'all') {
        console.log('All owners selected - reloading page...');
        try {
            window.location.reload();
            return;
        } catch (error) {
            console.error('Error during page reload:', error);
            restoreOriginalStructure();
            updateFilterMessage(selectedOwner);
            return;
        }
    }
    
    const tables = document.querySelectorAll('table[id$="-table"]');
    
    tables.forEach(function(table) {
        table.classList.add('filtering-active');
        
        const tbody = table.querySelector('tbody');
        if (!tbody) return;
        
        const rows = Array.from(tbody.querySelectorAll('tr'));
        let visibleCount = 0;
        
        // Group rows by test name
        const testGroups = groupRowsByTestName(rows);
        
        // Filter each test group
        testGroups.forEach(function(group) {
            if (group.length === 0) return;
            
            const firstRow = group[0];
            const ownerCell = firstRow.querySelector('.owner-cell');
            if (!ownerCell) return;
            
            const ownerName = ownerCell.textContent.trim();
            const shouldShowGroup = (selectedOwner === 'all' || ownerName === selectedOwner);
            
            if (shouldShowGroup) {
                // Show group
                showTestGroup(group);
                visibleCount += group.length;
                
                // Update OS/Stats columns and highlighting
                ensureAllRowsHaveOsData(group);
                updateOsStatsRowspan(group);
                highlightNewFailures(group);
            } else {
                // Hide group
                hideTestGroup(group);
            }
        });
        
        // Update section visibility and counts
        updateSection(table, visibleCount);
    });
    
    updateFilterMessage(selectedOwner);
}

/**
 * Group rows by test name
 * @param {Array} rows - Table rows
 * @returns {Array} Grouped rows
 */
function groupRowsByTestName(rows) {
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
    
    return testGroups;
}

/**
 * Show test group
 * @param {Array} group - Test group rows
 */
function showTestGroup(group) {
    group.forEach(function(row) {
        row.style.display = '';
    });
    
    const firstRow = group[0];
    const testNameCell = firstRow.querySelector('td[id]');
    const ownerCell = firstRow.querySelector('.owner-cell');
    if (testNameCell) testNameCell.setAttribute('rowspan', group.length);
    if (ownerCell) ownerCell.setAttribute('rowspan', group.length);
}

/**
 * Hide test group
 * @param {Array} group - Test group rows
 */
function hideTestGroup(group) {
    group.forEach(function(row) {
        row.style.display = 'none';
    });
}

/**
 * Update section visibility and counts
 * @param {HTMLElement} table - Table element
 * @param {number} visibleCount - Number of visible rows
 */
function updateSection(table, visibleCount) {
    const sectionId = table.id.replace('-table', '-section');
    const section = document.getElementById(sectionId);
    
    if (!section) return;
    
    // Update section count
    const header = section.querySelector('.section-header h2');
    if (header) {
        const headerText = header.textContent;
        const baseTitle = headerText.split(' (')[0];
        header.textContent = baseTitle + ' (' + visibleCount + ')';
    }
    
    // Show/hide section
    if (visibleCount === 0) {
        section.style.display = 'none';
    } else {
        section.style.display = '';
        
        // Maintain collapsed/expanded state
        const sectionHeader = section.querySelector('.section-header');
        const sectionContent = section.querySelector('.section-content');
        
        if (sectionHeader && sectionContent) {
            if (sectionHeader.classList.contains('collapsed')) {
                sectionContent.classList.add('collapsed');
            } else {
                sectionContent.classList.remove('collapsed');
            }
        }
    }
}

/**
 * Update filter message
 * @param {string} selectedOwner - Selected owner
 */
export function updateFilterMessage(selectedOwner) {
    const sections = document.querySelectorAll('.collapsible-section');
    let visibleSections = 0;
    let totalResults = 0;
    
    sections.forEach(function(section) {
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
    
    // Remove existing message
    const existingMessage = document.querySelector('.filter-message');
    if (existingMessage) {
        existingMessage.remove();
    }
    
    // Add filter status message
    if (selectedOwner !== 'all') {
        const filterContainer = document.querySelector('.filter-container');
        if (filterContainer) {
            const messageDiv = document.createElement('div');
            messageDiv.className = 'filter-message';
            
            if (visibleSections === 0) {
                messageDiv.innerHTML = '<strong>No results found for owner "' + selectedOwner + '"</strong>';
                messageDiv.style.color = '#f44336';
            } else {
                messageDiv.innerHTML = 'Showing ' + totalResults + ' result(s) across ' + 
                    visibleSections + ' section(s) for owner "' + selectedOwner + '"';
                messageDiv.style.color = '#1e88e5';
            }
            
            messageDiv.style.marginTop = '10px';
            messageDiv.style.fontSize = '14px';
            messageDiv.style.fontWeight = '500';
            
            filterContainer.appendChild(messageDiv);
        }
    }
}

