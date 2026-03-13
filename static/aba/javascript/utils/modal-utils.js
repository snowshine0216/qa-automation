/**
 * ABA Modal Utilities
 * Advanced modal functionality for ABA reports
 */

/**
 * Initialize synchronized scrolling for log comparison
 */
export function initializeSynchronizedScrolling() {
    var actualLogContent = document.getElementById('actualLogContent');
    var comparedLogContent = document.getElementById('comparedLogContent');

    if (!actualLogContent || !comparedLogContent) {
        console.warn('Log comparison elements not found');
        return;
    }

    var isScrolling = false;

    function syncScroll(sourceElement, targetElement) {
        if (isScrolling) return;
        isScrolling = true;

        var sourceScrollTop = sourceElement.scrollTop;
        var sourceScrollHeight = sourceElement.scrollHeight - sourceElement.clientHeight;
        var targetScrollHeight = targetElement.scrollHeight - targetElement.clientHeight;

        if (sourceScrollHeight > 0) {
            var scrollRatio = sourceScrollTop / sourceScrollHeight;
            targetElement.scrollTop = scrollRatio * targetScrollHeight;
        }

        setTimeout(function() {
            isScrolling = false;
        }, 10);
    }

    // Add scroll event listeners
    actualLogContent.addEventListener('scroll', function() {
        syncScroll(actualLogContent, comparedLogContent);
    });

    comparedLogContent.addEventListener('scroll', function() {
        syncScroll(comparedLogContent, actualLogContent);
    });

    console.log('Synchronized scrolling initialized for log comparison');
}

/**
 * Generate diff highlighting between two logs
 * @param {string} actualLog - Actual log content
 * @param {string} comparedLog - Compared log content
 * @returns {Object} Object with actualHighlighted and comparedHighlighted properties
 */
export function generateDiffHighlight(actualLog, comparedLog) {
    // If logs are identical, return them as-is
    if (actualLog === comparedLog) {
        return {
            actualHighlighted: actualLog,
            comparedHighlighted: comparedLog
        };
    }

    // Split logs into lines for comparison
    var actualLines = actualLog.split('\n');
    var comparedLines = comparedLog.split('\n');

    // Simple line-by-line diff highlighting
    var actualHighlighted = [];
    var comparedHighlighted = [];

    var maxLines = Math.max(actualLines.length, comparedLines.length);

    for (var i = 0; i < maxLines; i++) {
        var actualLine = i < actualLines.length ? actualLines[i] : '';
        var comparedLine = i < comparedLines.length ? comparedLines[i] : '';

        if (actualLine === comparedLine) {
            // Lines are identical
            actualHighlighted.push(actualLine);
            comparedHighlighted.push(comparedLine);
        } else {
            // Lines are different - highlight them
            if (actualLine) {
                actualHighlighted.push('<span class="diff-line-different">' + actualLine + '</span>');
            } else {
                actualHighlighted.push('<span class="diff-line-missing">[Line missing in actual log]</span>');
            }

            if (comparedLine) {
                comparedHighlighted.push('<span class="diff-line-different">' + comparedLine + '</span>');
            } else {
                comparedHighlighted.push('<span class="diff-line-missing">[Line missing in compared log]</span>');
            }
        }
    }

    return {
        actualHighlighted: actualHighlighted.join('\n'),
        comparedHighlighted: comparedHighlighted.join('\n')
    };
}

/**
 * Disable body scrolling (for modal overlays)
 */
export function disableBodyScroll() {
    // Store the current scroll position
    var scrollTop = window.pageYOffset || document.documentElement.scrollTop;
    var scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;

    // Store scroll position for restoration
    document.body.setAttribute('data-scroll-top', scrollTop);
    document.body.setAttribute('data-scroll-left', scrollLeft);

    // Disable scrolling by setting overflow hidden and fixing position
    document.body.style.overflow = 'hidden';
    document.body.style.position = 'fixed';
    document.body.style.top = '-' + scrollTop + 'px';
    document.body.style.left = '-' + scrollLeft + 'px';
    document.body.style.width = '100%';

    console.log('Body scroll disabled for modal');
}

/**
 * Enable body scrolling (restore after modal closes)
 */
export function enableBodyScroll() {
    // Get stored scroll position
    var scrollTop = parseInt(document.body.getAttribute('data-scroll-top') || '0', 10);
    var scrollLeft = parseInt(document.body.getAttribute('data-scroll-left') || '0', 10);

    // Restore body styles
    document.body.style.overflow = '';
    document.body.style.position = '';
    document.body.style.top = '';
    document.body.style.left = '';
    document.body.style.width = '';

    // Restore scroll position
    window.scrollTo(scrollLeft, scrollTop);

    // Clean up stored attributes
    document.body.removeAttribute('data-scroll-top');
    document.body.removeAttribute('data-scroll-left');

    console.log('Body scroll enabled - restored to position:', scrollTop, scrollLeft);
}