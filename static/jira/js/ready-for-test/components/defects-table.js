/**
 * Defects Table Component.
 * Handles rendering and interaction with the defects table.
 */

// Inline HTML escaping function
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

export class DefectsTable {
  constructor(tableBodyId, onViewClick) {
    this.tbody = document.getElementById(tableBodyId);
    this.onViewClick = onViewClick;
  }

  render(defects) {
    this.tbody.innerHTML = '';
    
    if (!defects || defects.length === 0) {
      const row = document.createElement('tr');
      row.innerHTML = '<td colspan="6" class="text-center text-muted">No defects found</td>';
      this.tbody.appendChild(row);
      return;
    }

    defects.forEach(defect => {
      const row = this.createRow(defect);
      this.tbody.appendChild(row);
    });

    // Update count badge
    const countBadge = document.getElementById('defectCount');
    if (countBadge) {
      countBadge.textContent = defects.length;
    }
  }

  createRow(defect) {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td><a href="${escapeHtml(defect.jira_url)}" target="_blank">${escapeHtml(defect.issue_key)}</a></td>
      <td>${escapeHtml(defect.summary)}</td>
      <td>${escapeHtml(defect.priority || 'N/A')}</td>
      <td>${escapeHtml(defect.status)}</td>
      <td>${escapeHtml(defect.assignee)}</td>
      <td>
        <button class="btn btn-sm btn-primary view-btn" data-issue-key="${escapeHtml(defect.issue_key)}">
          <i class="bi bi-eye"></i> View
        </button>
      </td>
    `;
    
    row.querySelector('.view-btn').addEventListener('click', (e) => {
      this.onViewClick(e.target.closest('button').dataset.issueKey);
    });
    
    return row;
  }
}
