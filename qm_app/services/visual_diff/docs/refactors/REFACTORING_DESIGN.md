# Visual Diff Service Refactoring Design

**⚠️ This document has been split into organized files**

## 📋 New Documentation Structure

This large design document (2265 lines) has been reorganized into focused, maintainable files:


## 🎯 Executive Summary

This document outlines the refactoring plan for the Visual Diff Service to modernize its architecture by:
1. Replacing threading with **Celery** for background tasks
2. Using **ImageConvertService** with **MinIO S3 storage** for image conversion and persistence
3. Using **VisionAPIService** for AI analysis
4. Implementing **tenacity** for retry logic
5. Adding **historical report viewing** feature with MinIO presigned URLs
6. Simplifying cache management (single toggle)
7. Comprehensive test coverage

## Table of Contents

1. [Current Architecture Issues](#current-architecture-issues)
2. [Refactoring Goals](#refactoring-goals)
3. [New Architecture](#new-architecture)
4. [Component Design](#component-design)
5. [Database Schema Updates](#database-schema-updates)
6. [API Design](#api-design)
7. [Frontend Updates](#frontend-updates)
8. [Testing Strategy](#testing-strategy)
9. [Migration Plan](#migration-plan)

---

## Current Architecture Issues

### 1. Background Processing
**Problem**: Uses `threading.Thread` for background tasks
```python
# Current (ANTI-PATTERN)
thread = threading.Thread(target=run_analysis)
thread.daemon = True
thread.start()
```
**Issues**:
- No task persistence across server restarts
- Module-level dictionaries for state (`_task_status`)
- No distributed task support
- Poor error recovery

### 2. Image Conversion
**Problem**: Custom implementation in `ImageURLConverter`
- Duplicates functionality from `ImageConvertService`
- Inconsistent caching strategy
- No standardized retry logic

### 3. Vision API Integration
**Problem**: Custom `VisionLLMService` implementation
- Duplicates functionality from `VisionAPIService`
- Inconsistent with other services
- No standardized error handling

### 4. Cache Management
**Problem**: Two separate cache toggles (`use_db`, `force_refresh`)
- Confusing UX
- Complex logic branches

### 5. No Historical Reports
**Problem**: Cannot view previous analysis results
- Each analysis is ephemeral
- No audit trail
- Cannot compare analyses over time

---

## Refactoring Goals

### Primary Objectives
1. ✅ **Celery Integration**: Replace threading with proper task queue
2. ✅ **Service Reuse**: Use existing `ImageConvertService` and `VisionAPIService`
3. ✅ **Retry Logic**: Standardize with `tenacity`
4. ✅ **Historical Reports**: Add persistent report storage and viewing
5. ✅ **Simplified Caching**: Single cache toggle with clear semantics
6. ✅ **Comprehensive Tests**: Unit, integration, and E2E tests

### Design Principles
- Follow Django conventions from `.cursor/rules/django-conventions.mdc`
- Follow frontend conventions from `.cursor/rules/frontend-conventions.mdc`
- Follow development workflow from `.cursor/rules/development-workflow.mdc`
- Maintain backward compatibility where possible
- Minimize breaking changes to existing API

---

## New Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (Web UI)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Configuration│  │   Console    │  │    Report    │      │
│  │     Form     │  │   Monitor    │  │   History    │ NEW  │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                             ↓ HTTP/Polling
┌─────────────────────────────────────────────────────────────┐
│                    Django Views Layer                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Dashboard  │  │  Analysis    │  │   Report     │ NEW  │
│  │     View     │  │     API      │  │   History    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────┐
│                      Celery Task Queue                       │
│  ┌─────────────────────────────────────────────────────┐   │
│  │         visual_diff_analysis_task (Celery)          │   │
│  │  - Task state management via Celery backend         │   │
│  │  - Progress updates via cache                       │   │
│  │  - Automatic retry on failure                       │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
          ↓              ↓              ↓              ↓
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│    Page      │ │    Image     │ │   Vision     │ │    Report    │
│   Scraper    │ │   Convert    │ │     API      │ │  Generator   │
│  (existing)  │ │   Service    │ │   Service    │ │  (updated)   │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
          ↓              ↓              ↓              ↓
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Jenkins    │ │   Redis      │ │  OpenRouter  │ │  PostgreSQL  │
│     API      │ │    Cache     │ │     API      │ │   Database   │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
```

### Key Changes

1. **Celery Task**: `visual_diff_analysis_task` replaces threading
2. **ImageConvertService**: Replaces `ImageURLConverter` with MinIO S3 storage
3. **VisionAPIService**: Replaces `VisionLLMService`
4. **Report Persistence**: New `VisualDiffAnalysisReport` model with MinIO object keys
5. **Single Cache Toggle**: `cache_enabled` (replaces `use_db` + `force_refresh`)
6. **MinIO S3 Storage**: Dedicated `viz-diff-analyze` bucket for image storage with presigned URLs

---

## Component Design

### 1. Celery Task
**File**: `qm_app/services/visual_diff/tasks.py` (NEW)
**Reference**: [REFACTORING_CELERY_TASKS.md](./REFACTORING_CELERY_TASKS.md)

### 2. Updated VisualDiffAnalyzer

**File**: `qm_app/services/visual_diff/main.py` (UPDATED)
**Reference**: [REFACTORING_ANALYZER.md](./REFACTORING_ANALYZER.md)

### 3. ImageURLConverter Refactoring
**File**: `qm_app/services/visual_diff/image_analyzer/image_url_converter.py` (REFACTORED)
**Reference** [REFACTORING_IMAGE_URLCONVERT.md](./REFACTORING_IMAGE_URLCONVERT.md)


### 4. ImageProcessor Refactoring

**File**: `qm_app/services/visual_diff/image_analyzer/image_processor.py` (REFACTORED)
**Reference** [REFACTORING_IMAGE_PROCESSOR.md](./REFACTORING_IMAGE_PROCESSOR.md)

---

## Database Schema Updates
**Reference**: [REFACTORING_DATABASE.md](./REFACTORING_DATABASE.md)

---

## API Design
**Reference**: [REFACTORING_API.md](./REFACTORING_API.md)

---

## Frontend Updates
**Reference**: [REFACTORING_FRONTEND.md](./REFACTORING_FRONTEND.md)


---

## Testing Strategy
**Reference**: [REFACTORING_TESTING.md](./REFACTORING_TESTING.md)


---

## Configuration Updates

### Celery Configuration

**File**: `quality_management/celeryconfig.py` (UPDATED)

```python
# Visual Diff task routing
task_routes = {
    'qm_app.services.visual_diff.tasks.visual_diff_analysis_task': {
        'queue': 'visual_diff',
        'routing_key': 'visual_diff.analysis'
    }
}

# Task time limits
task_time_limit = 3600  # 1 hour max
task_soft_time_limit = 3300  # 55 minutes soft limit
```

### Docker Compose (for development)

**File**: `docker-compose.yml` (UPDATED)

```yaml
services:
  celery_worker:
    build: .
    command: celery -A quality_management worker -Q visual_diff -l info
    volumes:
      - .:/app
    environment:
      - DJANGO_SETTINGS_MODULE=quality_management.settings
    depends_on:
      - redis
      - postgres
```

---

## Appendix

### A. Cache Strategy Comparison

| Aspect | Old (use_db + force_refresh) | New (cache_enabled) |
|--------|------------------------------|-----------------|
| **Toggles** | 2 (confusing) | 1 (simple) |
| **Semantics** | use_db=True, force_refresh=False = use cache | cache_enabled=True = use cache |
| **Fresh analysis** | use_db=False OR force_refresh=True | cache_enabled=False |
| **User understanding** | Low (two toggles, unclear interaction) | High (single clear toggle) |

### B. Service Integration Benefits

| Component | Old | New | Benefit |
|-----------|-----|-----|---------|
| **Image Conversion** | Custom `ImageURLConverter` | `ImageConvertService` | Reuse, consistency, Redis caching |
| **Vision API** | Custom `VisionLLMService` | `VisionAPIService` | Reuse, standardized error handling |
| **Retry Logic** | Custom try/catch | `tenacity` | Declarative, configurable, tested |
| **Background Tasks** | `threading.Thread` | Celery | Persistent, distributed, monitored |

### C. Testing Checklist

- [ ] Unit test: ImageConvertService integration
- [ ] Unit test: VisionAPIService integration
- [ ] Unit test: Tenacity retry logic
- [ ] Unit test: Report persistence
- [ ] Integration test: Celery task execution
- [ ] Integration test: End-to-end analysis flow
- [ ] API test: Input validation
- [ ] API test: Report history pagination
- [ ] E2E test: Start analysis → View result
- [ ] E2E test: View historical reports
- [ ] E2E test: Re-analyze from history
- [ ] Performance test: Concurrent analyses
- [ ] Performance test: Large job analysis (100+ tests)

---

## Summary

This refactoring design modernizes the Visual Diff Service by:

1. ✅ **Celery**: Replaces threading with proper task queue
2. ✅ **ImageConvertService with MinIO S3**: Reuses existing service with dedicated `viz-diff-analyze` bucket for efficient image storage
3. ✅ **VisionAPIService**: Reuses existing service for AI analysis
4. ✅ **Tenacity**: Standardizes retry logic
5. ✅ **Report History with MinIO**: Adds persistent report storage with presigned URLs for image retrieval
6. ✅ **Simplified Caching**: Single `cache_enabled` toggle
7. ✅ **Comprehensive Tests**: Unit, integration, and E2E coverage
8. ✅ **Scalability**: MinIO storage handles hundreds of images efficiently with automatic lifecycle management

The design adheres to all project conventions and provides a clear migration path with minimal breaking changes.

