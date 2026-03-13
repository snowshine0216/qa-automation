# Downloads Management Workflow

## Overview

The Downloads Management feature provides a centralized file storage and management system within the Quality Management Dashboard. Users can browse, download, upload, and manage files stored in the downloads folder. The feature implements role-based access control where anyone can view and download files, but only authenticated users can delete files.

## Features

### Core Capabilities

| Feature | Access Level | Description |
|---------|--------------|-------------|
| **List Files** | Public | View all available files with metadata |
| **Download Files** | Public | Download any file from the repository |
| **Upload Files** | Public | Upload single or multiple files |
| **Delete Files** | Authenticated Only | Remove files from the repository |

### User Interface

The Downloads page provides:
- **File List**: Sortable table showing file name, size, and modification date
- **File Type Icons**: Visual indicators based on file extension
- **Upload Form**: Multi-file upload with progress tracking
- **Delete Confirmation**: Modal confirmation for authenticated delete operations
- **Toast Notifications**: Non-blocking feedback for all operations

## Workflow Steps

### Step 1: Browse Files

1. Navigate to the Downloads page (`/downloads/`)
2. The file list loads automatically on page load
3. Files are sorted by modification date (newest first)
4. Each file shows:
   - File type icon (based on extension)
   - File name
   - File size (human-readable format)
   - Last modified time (relative or absolute)

**User Action**:
- Click "Refresh" button to reload the file list

### Step 2: Download Files

1. Locate the desired file in the list
2. Click the "Download" button on the file row
3. The file downloads immediately via browser

**User Action**:
- No authentication required
- A toast notification confirms the download started

### Step 3: Upload Files

1. Click the "Upload File" button in the action bar
2. The upload form expands
3. Click "Choose Files" or drag files to select
4. Multiple files can be selected at once
5. Click "Upload" to start the upload process
6. Progress bar shows upload status for each file
7. On completion, the form closes and file list refreshes

**User Action**:
- Maximum file size: 100MB per file
- Files with duplicate names are rejected
- Upload results shown via toast notifications

### Step 4: Delete Files (Authenticated Users Only)

1. Log in to the application (if not already)
2. The "Delete" button appears for each file
3. Click "Delete" on the file to remove
4. Confirm deletion in the modal dialog
5. File is permanently removed

**User Action**:
- Must be authenticated to see/use delete buttons
- Cannot be undone - confirmation required
- Toast notification confirms deletion

## API Endpoints

### List Files
`GET /api/downloads/list/`

**Response:**
```json
{
    "success": true,
    "files": [
        {
            "name": "report.pdf",
            "size": 1048576,
            "modified": 1700000000,
            "url": "/api/downloads/file/report.pdf"
        }
    ],
    "count": 1
}
```

### Download File
`GET /api/downloads/file/<filename>`

**Response:** File content with appropriate Content-Type header

### Upload File
`POST /api/downloads/upload/`

**Request:** `multipart/form-data` with `file` field

**Response:**
```json
{
    "success": true,
    "message": "File \"report.pdf\" uploaded successfully",
    "file": {
        "name": "report.pdf",
        "size": 1048576,
        "modified": 1700000000,
        "url": "/api/downloads/file/report.pdf"
    }
}
```

### Delete File
`POST /api/downloads/delete/<filename>`

**Response:**
```json
{
    "success": true,
    "message": "File \"report.pdf\" deleted successfully"
}
```

**Error Response (403 - Not Authenticated):**
```json
{
    "success": false,
    "error": "Authentication required. Please log in to delete files."
}
```

## Frontend Architecture

### Module Structure

The downloads feature follows the service/component/utility pattern:

```
static/others/js/downloads/
├── config.js                    # Configuration constants
├── main.js                      # Main entry point and orchestrator
├── services/
│   └── downloads-api.js         # API communication service
├── components/
│   ├── file-list.js             # File list table component
│   ├── upload-manager.js        # Upload form and multi-file handling
│   ├── delete-modal.js          # Delete confirmation modal
│   └── toast.js                 # Toast notification component
└── utils/
    └── helpers.js               # Helper functions (formatters, icons)
```

### Component Details

| Component | Lines | Purpose |
|-----------|-------|---------|
| `config.js` | ~25 | API endpoints, upload limits, UI settings |
| `main.js` | ~165 | Application initialization and coordination |
| `downloads-api.js` | ~90 | All API calls with error handling |
| `file-list.js` | ~115 | File table rendering and row actions |
| `upload-manager.js` | ~135 | Multi-file upload with progress |
| `delete-modal.js` | ~85 | Modal for delete confirmation |
| `toast.js` | ~100 | Bootstrap toast notifications |
| `helpers.js` | ~125 | File icons, formatters, CSRF token |

### Files Modified

| File | Purpose |
|------|---------|
| `templates/others/downloads.html` | Main UI template |
| `static/others/js/downloads/` | Modular JavaScript (all files) |
| `static/others/css/downloads.css` | Page-specific styles |
| `qm_app/views/download_views/downloads_view.py` | Backend API endpoints |
| `qm_app/urls/downloads_urls.py` | URL routing |
| `webpack.config.js` | Build configuration |

### Data Flow

```mermaid
graph TD
    User[User] --> UI[Downloads Page]
    
    subgraph Frontend
        UI --> Main[main.js]
        Main --> API[downloads-api.js]
        Main --> FileList[file-list.js]
        Main --> Upload[upload-manager.js]
        Main --> Delete[delete-modal.js]
        Main --> Toast[toast.js]
    end
    
    API -->|HTTP| Backend[Django Views]
    
    subgraph Backend Views
        Backend --> List[list_downloads]
        Backend --> Download[download_file]
        Backend --> Upload2[upload_file]
        Backend --> Delete2[delete_file]
    end
    
    List -->|Read| FS[(File System)]
    Download -->|Read| FS
    Upload2 -->|Write| FS
    Delete2 -->|Delete| FS
```

## Authentication Flow

```
Page Load
    │
    ├── Check user.is_authenticated
    │   │
    │   ├── True: Set data-authenticated="true"
    │   │   └── JS shows delete buttons
    │   │
    │   └── False: Set data-authenticated="false"
    │       └── JS hides delete buttons
    │
Delete Request (if authenticated)
    │
    ├── Show confirmation modal
    │
    └── On confirm: POST to delete endpoint
        │
        ├── Success: Toast notification + refresh list
        │
        └── 403 Error: Toast "Authentication required"
```

## Error Handling

### Frontend Errors
- **API Errors**: Caught in API service, displayed via toast
- **Network Errors**: Caught in API service with user-friendly message
- **Upload Validation**: File size and name checks before upload
- **Empty Files**: Rejected with specific error message

### Backend Errors
- **File Not Found**: 404 response with JSON error
- **Authentication Required**: 403 response for delete operations
- **File Already Exists**: 409 response for duplicate uploads
- **Server Errors**: 500 response with error details

## Best Practices

1. **Refresh After Changes**: The file list auto-refreshes after upload/delete
2. **Multiple File Upload**: Select multiple files at once for batch upload
3. **Check File Size**: Files over 100MB will be rejected
4. **Unique Names**: Ensure file names are unique before uploading
5. **Log In First**: Log in before attempting to delete files

## Security Considerations

- **Path Traversal Prevention**: Filenames are sanitized with `os.path.basename()`
- **Authentication Check**: Delete operations require authenticated session
- **CSRF Protection**: All POST requests include CSRF token
- **Content-Type Detection**: Proper MIME types for downloads
- **XSS Prevention**: All displayed text is HTML-escaped

## Configuration

### Settings

```python
# settings.py
DOWNLOADS_DIR = os.path.join(BASE_DIR, 'downloads')
```

### JavaScript Config

```javascript
// config.js
export const CONFIG = {
    api: {
        endpoints: {
            list: '/api/downloads/list/',
            download: '/api/downloads/file/',
            upload: '/api/downloads/upload/',
            delete: '/api/downloads/delete/'
        }
    },
    upload: {
        maxFileSize: 100 * 1024 * 1024  // 100MB
    }
};
```

## Related Documentation

- [Frontend Conventions](../../.cursor/rules/frontend-conventions.mdc)
- [Django Conventions](../../.cursor/rules/django-conventions.mdc)








