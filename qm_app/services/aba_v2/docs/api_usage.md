# ABA V2 API Usage

## Base URL
All API endpoints are relative to the application root.

## API Proxy Pattern

All ABA API calls should go through the proxy endpoint for proper handling and timeout management.

### Proxy Endpoint
**POST** `/aba/call-api/`

This is the main entry point for all ABA API operations. It wraps the actual API calls with proper timeout and error handling.

**Request Format:**
```json
{
    "endpoint": "/api/aba/<operation>",
    "payload": {
        // Operation-specific parameters
    }
}
```

## Available Operations

### 1. Sync Builds
Syncs builds from the external source within a specified range.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/sync-builds",
    "payload": {
        "start_number": "11.5.0600.0100",
        "end_number": "11.5.0600.0105"
    }
}
```

**Response:**
```json
{
    "status": "success",
    "message": "Successfully synced 5 builds...",
    "synced_builds": ["..."],
    "tracker_stats": { ... }
}
```

### 2. Sync Tests
Syncs test results for specific builds.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/sync-tests",
    "payload": {
        "build_numbers": ["11.5.0600.0100", "11.5.0600.0101"]
    }
}
```

### 3. Store RAG Data
Stores RAG (Retrieval-Augmented Generation) data for analysis.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/store-rag-data",
    "payload": {
        "build_number": "11.5.0600.0100"
    }
}
```

### 4. Store Notes
Stores test notes for analysis.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/store-notes",
    "payload": {
        "build_number": "11.5.0600.0100"
    }
}
```

### 5. Analyze Notes
Analyzes stored test notes.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/analyze-notes",
    "payload": {
        "build_number": "11.5.0600.0100"
    }
}
```

### 6. Analyze Build
Performs full analysis on a specific build.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/analyze-build",
    "payload": {
        "build_number": "11.5.0600.0100",
        "consolidate_status": 0
    }
}
```

**Response:**
```json
{
    "status": "success",
    "message": "Build analyzed successfully",
    "analysis_result": true
}
```

### 7. Generate Report
Generates HTML reports for an analyzed build.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/generate-report",
    "payload": {
        "build_number": "11.5.0600.0100",
        "consolidate_status": 0,
        "return_file": false
    }
}
```

**Response:**
```json
{
    "status": "success",
    "report_paths": ["/path/to/report.html"]
}
```

### 8. Full Workflow
Runs the complete pipeline: Sync -> Store RAG -> Prepare -> Analyze -> Report.

**Request via Proxy:**
```json
{
    "endpoint": "/api/aba/full-workflow",
    "payload": {
        "build_number": "11.5.0600.0100",
        "consolidate_status": 0,
        "use_existing_analysis": false
    }
}
```

## UI Views

### Analysis Dashboard
**URL**: `/aba/analysis/`
- Provides a UI to trigger all the above APIs.
- Displays latest builds and generated reports.

### View Report
**URL**: `/aba/report/view/?path=/path/to/report.html`
- Renders the generated HTML report.
- If no path is provided, lists all available reports.
