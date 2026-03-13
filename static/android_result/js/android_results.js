// Android Results Management JavaScript

document.addEventListener('DOMContentLoaded', function() {
    // Elements
    const selectAllCheckbox = document.getElementById('select-all');
    const suiteCheckboxes = document.querySelectorAll('.suite-checkbox');
    const selectedCountSpan = document.getElementById('selected-count');
    const updateBaselineBtn = document.getElementById('update-baseline-btn');
    const updateDefectsBtn = document.getElementById('update-defects-btn');
    const bulkActionForm = document.getElementById('bulk-action-form');
    const syncForm = document.getElementById('sync-form');
    const loadingOverlay = document.getElementById('loading-overlay');
    const defectsModal = document.getElementById('defects-modal');
    const defectsInput = document.getElementById('defects-input');
    const closeModal = document.getElementById('close-modal');
    const cancelDefects = document.getElementById('cancel-defects');
    const confirmDefects = document.getElementById('confirm-defects');

    // Initialize
    init();

    function init() {
        setupEventListeners();
        updateSelectionState();
        addStatusIndicators();
    }

    function setupEventListeners() {
        // Select all checkbox
        selectAllCheckbox.addEventListener('change', handleSelectAll);

        // Individual suite checkboxes
        suiteCheckboxes.forEach(checkbox => {
            checkbox.addEventListener('change', handleSuiteSelection);
        });

        // Action buttons
        updateBaselineBtn.addEventListener('click', handleUpdateBaseline);
        updateDefectsBtn.addEventListener('click', handleUpdateDefects);

        // Sync form
        syncForm.addEventListener('submit', handleSyncResults);

        // Modal events
        closeModal.addEventListener('click', hideDefectsModal);
        cancelDefects.addEventListener('click', hideDefectsModal);
        confirmDefects.addEventListener('click', handleConfirmDefects);

        // Close modal on outside click
        defectsModal.addEventListener('click', function(e) {
            if (e.target === defectsModal) {
                hideDefectsModal();
            }
        });

        // Close modal on Escape key
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape' && defectsModal.classList.contains('show')) {
                hideDefectsModal();
            }
        });
    }

    function handleSelectAll(e) {
        const isChecked = e.target.checked;
        suiteCheckboxes.forEach(checkbox => {
            checkbox.checked = isChecked;
        });
        updateSelectionState();
    }

    function handleSuiteSelection(e) {
        // Update select all checkbox state
        const allChecked = Array.from(suiteCheckboxes).every(cb => cb.checked);
        const someChecked = Array.from(suiteCheckboxes).some(cb => cb.checked);
        
        selectAllCheckbox.checked = allChecked;
        selectAllCheckbox.indeterminate = someChecked && !allChecked;

        updateSelectionState();
    }

    // Update selected count and button states
    function updateSelectionState() {
        const checkboxes = document.querySelectorAll('.suite-checkbox:checked');
        const count = checkboxes.length;
        
        selectedCountSpan.textContent = count;
        
        // Enable/disable action buttons
        const hasSelection = count > 0;
        updateBaselineBtn.disabled = !hasSelection;
        updateDefectsBtn.disabled = !hasSelection;
    }
    
    // Handle bulk baseline update
    function handleUpdateBaseline(e) {
        e.preventDefault();
        
        const selectedCheckboxes = document.querySelectorAll('.suite-checkbox:checked');
        console.log('Selected checkboxes:', selectedCheckboxes.length);
        
        const testIds = Array.from(selectedCheckboxes).map(cb => cb.value);
        const suiteNames = Array.from(selectedCheckboxes).map(cb => {
            const row = cb.closest('tr');
            return row.dataset.suite;
        });
        
        console.log('Test IDs:', testIds);
        console.log('Suite Names:', suiteNames);
        
        if (testIds.length === 0) {
            alert('Please select at least one test result to update.');
            return;
        }
        
        // Validate that we have both test IDs and suite names
        if (suiteNames.length === 0 || suiteNames.some(suite => !suite)) {
            alert('Error: Could not extract suite names. Please refresh the page and try again.');
            return;
        }
        
        if (confirm(`Update baseline for ${testIds.length} selected test(s)? This will replace baseline images with current outputs.`)) {
            showLoadingOverlay();
            
            const formData = new FormData();
            formData.append('action', 'update_baseline');
            
            // Add both test IDs and suite names
            testIds.forEach(id => {
                if (id) {
                    formData.append('test_ids', id);
                    console.log('Added test_id:', id);
                }
            });
            suiteNames.forEach(suite => {
                if (suite) {
                    formData.append('suites', suite);
                    console.log('Added suite:', suite);
                }
            });
            
            const csrfToken = getCsrfToken();
            console.log('Sending CSRF token for baseline update:', csrfToken);
            
            // Debug: Log all form data
            console.log('Baseline update form data entries:');
            for (let [key, value] of formData.entries()) {
                console.log(key, value);
            }
            
            fetch(window.location.href, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrfToken,
                }
            })
            .then(response => {
                hideLoadingOverlay();
                if (response.ok) {
                    location.reload();
                } else {
                    alert('Error updating baseline. Please try again.');
                }
            })
            .catch(error => {
                hideLoadingOverlay();
                console.error('Error:', error);
                alert('Error updating baseline. Please try again.');
            });
        }
    }
    
    // Handle defects update button click
    function handleUpdateDefects(e) {
        e.preventDefault();
        
        const selectedCheckboxes = document.querySelectorAll('.suite-checkbox:checked');
        
        if (selectedCheckboxes.length === 0) {
            alert('Please select at least one test result to update.');
            return;
        }
        
        showDefectsModal();
    }
    
    // Handle defects confirmation
    function handleConfirmDefects(e) {
        e.preventDefault();
        
        const selectedCheckboxes = document.querySelectorAll('.suite-checkbox:checked');
        const testIds = Array.from(selectedCheckboxes).map(cb => cb.value);
        const defectsText = defectsInput.value.trim();
        
        // Convert text to array
        const defectsArray = defectsText
            .split('\n')
            .map(line => line.trim())
            .filter(line => line.length > 0);

        if (defectsArray.length === 0) {
            alert('Please enter at least one defect.');
            return;
        }

        if (!confirm(`Update defects for ${testIds.length} selected test(s)?`)) {
            return;
        }
        
        hideDefectsModal();
        showLoadingOverlay();
        
        const formData = new FormData();
        formData.append('action', 'update_defects');
        formData.append('defects', JSON.stringify(defectsArray));
        testIds.forEach(id => {
            formData.append('test_ids', id);
        });
        
        const csrfToken = getCsrfToken();
        console.log('Sending CSRF token for defects update:', csrfToken);
        
        // Debug: Log all form data
        console.log('Defects update form data:');
        for (let [key, value] of formData.entries()) {
            console.log(key, value);
        }
        
        fetch(window.location.href, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken,
            }
        })
        .then(response => {
            hideLoadingOverlay();
            if (response.ok) {
                location.reload();
            } else {
                alert('Error updating defects. Please try again.');
            }
        })
        .catch(error => {
            hideLoadingOverlay();
            console.error('Error:', error);
            alert('Error updating defects. Please try again.');
        });
    }

    function handleSyncResults(e) {
        e.preventDefault();
        
        if (!confirm('Sync test results from remote host? This may take a few minutes.')) {
            return;
        }

        showLoadingOverlay();
        
        // Use fetch instead of form submit to maintain consistency
        const formData = new FormData();
        formData.append('action', 'sync');
        
        const csrfToken = getCsrfToken();
        console.log('Sending CSRF token for sync:', csrfToken);
        
        // Debug: Log all form data
        console.log('Sync form data:');
        for (let [key, value] of formData.entries()) {
            console.log(key, value);
        }
        
        fetch(window.location.href, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrfToken,
            }
        })
        .then(response => {
            hideLoadingOverlay();
            if (response.ok) {
                location.reload();
            } else {
                alert('Error syncing results. Please try again.');
            }
        })
        .catch(error => {
            hideLoadingOverlay();
            console.error('Error:', error);
            alert('Error syncing results. Please try again.');
        });
    }

    function showDefectsModal() {
        defectsModal.classList.add('show');
        defectsModal.style.display = 'block';
        defectsInput.focus();
    }

    function hideDefectsModal() {
        defectsModal.classList.remove('show');
        defectsModal.style.display = 'none';
        defectsInput.value = '';
    }

    function showLoadingOverlay() {
        loadingOverlay.classList.add('show');
        loadingOverlay.style.display = 'flex';
        
        // Disable all interactive elements
        document.querySelectorAll('button, input').forEach(el => {
            el.disabled = true;
        });
    }

    function hideLoadingOverlay() {
        loadingOverlay.classList.remove('show');
        loadingOverlay.style.display = 'none';
        
        // Re-enable interactive elements
        document.querySelectorAll('button, input').forEach(el => {
            el.disabled = false;
        });
        
        // Update button states based on selection
        updateSelectionState();
    }

    // Utility functions
    function getCsrfToken() {
        // Try multiple selectors to find CSRF token
        let csrfInput = document.querySelector('[name=csrfmiddlewaretoken]');
        if (!csrfInput) {
            csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
        }
        if (!csrfInput) {
            // Try to get from meta tag (if used)
            const csrfMeta = document.querySelector('meta[name="csrf-token"]');
            if (csrfMeta) {
                return csrfMeta.getAttribute('content');
            }
        }
        
        const token = csrfInput ? csrfInput.value : '';
        console.log('CSRF token found:', !!token);
        if (!token) {
            console.warn('CSRF token not found. Available CSRF inputs:', document.querySelectorAll('[name*="csrf"]'));
        }
        return token;
    }

    // Auto-refresh functionality (optional)
    function setupAutoRefresh() {
        // Refresh every 5 minutes if no user activity
        let lastActivity = Date.now();
        let refreshTimer;

        function resetRefreshTimer() {
            lastActivity = Date.now();
            clearTimeout(refreshTimer);
            refreshTimer = setTimeout(() => {
                if (Date.now() - lastActivity >= 300000) { // 5 minutes
                    if (confirm('Refresh page to see latest results?')) {
                        window.location.reload();
                    }
                }
            }, 300000);
        }

        // Track user activity
        ['mousedown', 'mousemove', 'keypress', 'scroll', 'touchstart'].forEach(event => {
            document.addEventListener(event, resetRefreshTimer, true);
        });

        resetRefreshTimer();
    }

    // Uncomment to enable auto-refresh
    // setupAutoRefresh();

    // Add keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + A to select all
        if ((e.ctrlKey || e.metaKey) && e.key === 'a' && e.target.tagName !== 'TEXTAREA') {
            e.preventDefault();
            selectAllCheckbox.click();
        }
        
        // Ctrl/Cmd + R to refresh (override default to show confirmation)
        if ((e.ctrlKey || e.metaKey) && e.key === 'r') {
            e.preventDefault();
            if (confirm('Refresh page to see latest results?')) {
                window.location.reload();
            }
        }
    });

    // Add status indicators for real-time feedback
    function addStatusIndicators() {
        const rows = document.querySelectorAll('.result-row');
        rows.forEach(row => {
            const suite = row.dataset.suite;
            const statusCell = row.querySelector('.status');
            const mismatchCount = parseInt(row.querySelector('.mismatch-count').textContent);
            const crashCount = parseInt(row.querySelector('.crash-count').textContent);
            
            // Add visual indicators based on test results
            if (crashCount > 0) {
                row.classList.add('has-crashes');
            } else if (mismatchCount > 0) {
                row.classList.add('has-mismatches');
            } else {
                row.classList.add('all-passed');
            }
        });
    }
}); 