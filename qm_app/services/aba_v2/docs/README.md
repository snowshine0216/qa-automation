# ABA V2 System Documentation

## Overview

The ABA (Automated Build Analysis) V2 system is a comprehensive solution for analyzing build results, categorizing failures, and generating detailed reports. It is built as a Django app within the Quality Tool Suite.

## Key Features

- **Automated Analysis**: Automatically analyzes build results and categorizes failures.
- **Async Job Tracking**: Robust tracking of asynchronous background jobs.
- **Report Generation**: Generates detailed HTML reports for build analysis.
- **Data Synchronization**: Syncs build and test data from external sources.
- **Performance Optimization**: Uses caching and efficient database queries.

## Directory Structure

- `qm_app/services/aba_v2/`: Core service layer.
  - `aba_analyze/`: Analysis logic and data preparation.
  - `aba_models/`: Data models and structures.
  - `aba_etl/`: ETL processes (Extract, Transform, Load).
  - `aba_migration/`: Migration scripts.
  - `async_job_tracker.py`: Async job tracking utility.
- `qm_app/views/`: Django views.
  - `aba_analysis.py`: UI views for analysis.
  - `aba_api.py`: API endpoints.
- `templates/aba/`: HTML templates for reports and dashboards.

## Getting Started

Refer to the following documents for more details:

- [Architecture](architecture.md)
- [Components](components.md)
- [API Usage](api_usage.md)
- [Future Enhancements](future_enhancements.md)
