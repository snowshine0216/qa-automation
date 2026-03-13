/**
 * Sprint Mapping Manager
 * Handles the UI and logic for mapping source sprints to target sprints
 */
export default class SprintMappingManager {
    constructor(containerId, sprints) {
        this.container = document.getElementById(containerId);
        this.sprints = sprints || [];
        this.mappings = [];
        this.mappingIdCounter = 0;
        this.onMappingChange = null; // Callback for when mappings change

        this.init();
    }

    init() {
        if (!this.container) {
            console.error('Sprint mapping container not found');
            return;
        }

        // Add initial empty mapping
        this.addMapping();
    }

    setSprints(sprints) {
        this.sprints = sprints;
        this.render();
    }

    addMapping() {
        const mappingId = ++this.mappingIdCounter;
        const mapping = {
            id: mappingId,
            sourceSprint: null,
            targetSprintId: null
        };
        
        this.mappings.push(mapping);
        this.render();
        this.notifyChange();
    }

    removeMapping(mappingId) {
        this.mappings = this.mappings.filter(m => m.id !== mappingId);
        this.render();
        this.notifyChange();
    }

    updateMapping(mappingId, field, value) {
        const mapping = this.mappings.find(m => m.id === mappingId);
        if (mapping) {
            mapping[field] = value;
            this.notifyChange();
        }
    }

    getMappings() {
        return this.mappings.filter(m => m.targetSprintId); // Only return valid mappings with target
    }

    isValid() {
        // At least one mapping must exist and have a target sprint
        return this.mappings.length > 0 && this.mappings.every(m => m.targetSprintId);
    }

    notifyChange() {
        if (this.onMappingChange) {
            this.onMappingChange(this.getMappings(), this.isValid());
        }
    }

    render() {
        if (!this.container) return;

        if (this.mappings.length === 0) {
            this.container.innerHTML = '<div class="alert alert-info">No sprint mappings configured. Click "Add Mapping" to start.</div>';
            return;
        }

        this.container.innerHTML = this.mappings.map(mapping => this.createMappingHTML(mapping)).join('');

        // Re-bind events
        this.bindEvents();
    }

    createMappingHTML(mapping) {
        return `
            <div class="card mb-3 sprint-mapping-pair" data-mapping-id="${mapping.id}">
                <div class="card-body p-3">
                    <div class="row align-items-end">
                        <div class="col-md-5">
                            <label class="form-label small text-muted">Source Sprint (Optional)</label>
                            <select class="form-select form-select-sm source-sprint-select" data-mapping-id="${mapping.id}">
                                <option value="">Select Source Sprint</option>
                                ${this.sprints.map(sprint => `
                                    <option value="${sprint.name}" ${mapping.sourceSprint === sprint.name ? 'selected' : ''}>
                                        ${sprint.name}
                                    </option>
                                `).join('')}
                            </select>
                        </div>
                        <div class="col-md-1 text-center">
                            <i class="fas fa-arrow-right text-muted"></i>
                        </div>
                        <div class="col-md-5">
                            <label class="form-label small text-muted">Target Sprint <span class="text-danger">*</span></label>
                            <select class="form-select form-select-sm target-sprint-select" data-mapping-id="${mapping.id}" required>
                                <option value="">Select Target Sprint</option>
                                ${this.sprints.map(sprint => `
                                    <option value="${sprint.id}" ${mapping.targetSprintId == sprint.id ? 'selected' : ''}>
                                        ${sprint.name}
                                    </option>
                                `).join('')}
                            </select>
                        </div>
                        <div class="col-md-1">
                            <button type="button" class="btn btn-outline-danger btn-sm w-100 remove-mapping-btn" data-mapping-id="${mapping.id}">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    bindEvents() {
        // Source select change
        this.container.querySelectorAll('.source-sprint-select').forEach(select => {
            select.addEventListener('change', (e) => {
                const mappingId = parseInt(e.target.dataset.mappingId);
                this.updateMapping(mappingId, 'sourceSprint', e.target.value || null);
            });
        });

        // Target select change
        this.container.querySelectorAll('.target-sprint-select').forEach(select => {
            select.addEventListener('change', (e) => {
                const mappingId = parseInt(e.target.dataset.mappingId);
                this.updateMapping(mappingId, 'targetSprintId', e.target.value || null);
            });
        });

        // Remove button click
        this.container.querySelectorAll('.remove-mapping-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const mappingId = parseInt(e.currentTarget.dataset.mappingId);
                this.removeMapping(mappingId);
            });
        });
    }
}
