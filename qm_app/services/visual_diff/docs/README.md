# Visual Diff Service Documentation

## Overview

The Visual Diff Service is an AI-powered visual regression testing tool that analyzes Jenkins CI test failures using Vision LLMs. It automatically scrapes test reports, analyzes screenshot differences, and generates comprehensive reports with AI-driven insights.

## Key Features

- **AI-Powered Analysis**: Uses Vision LLMs (Qwen, Mistral, etc.) to analyze visual differences
- **Jenkins Integration**: Scrapes Jenkins views and jobs for test reports
- **Database Caching**: Multi-level caching for performance optimization
- **Real-Time Progress**: Polling-based progress updates
- **Image Proxy**: CORS-bypass proxy for Jenkins images
- **Comprehensive Reports**: Categorized test results with AI analysis

## Architecture

```
Visual Diff Service
├── main.py                    # Main orchestrator (VisualDiffAnalyzer)
├── page_scraper/              # Jenkins scraping
│   └── web_scraper.py
├── image_analyzer/            # Image processing & AI analysis
│   ├── image_url_converter.py
│   ├── image_processor.py
│   └── vision_llm_service.py
├── report_generator/          # Report generation
│   └── report_generator.py
├── data_model.py              # Data models
└── vision_model_service.py    # Vision model configuration

Django Integration
├── views/visual_diff_views/   # Django views
│   ├── views.py              # Main views & API
│   ├── consumers.py          # WebSocket consumers (deprecated)
│   └── image_proxy.py        # CORS proxy
└── templates/visual_diff_ui/  # Frontend
    └── analysis.html         # Main UI

Static Assets
└── static/visual_diff/
    ├── css/analysis.css
    └── js/analysis.js
```

## Quick Start

### Web UI

1. Navigate to `/visual-diff/` in your browser
2. Enter Jenkins job/view URL
3. Configure analysis options
4. Click "Start Analysis"
5. Monitor progress in real-time console
6. View categorized results

### Programmatic Usage

```python
from qm_app.services.visual_diff.main import VisualDiffAnalyzer
from qm_app.services.visual_diff.data_model import JenkinsCredentials

credentials = JenkinsCredentials(
    username="your_username",
    password="your_api_token"
)

async with VisualDiffAnalyzer(
    jenkins_url="http://jenkins.example.com/view/MY_VIEW/",
    credentials=credentials,
    use_db=True,
    vision_model="qwen/qwen3-vl-8b-instruct"
) as analyzer:
    result = await analyzer.analyze(max_jobs=10)
    print(f"Failed: {result['failed_tests']}, Passed: {result['passed_tests']}")
```

## Documentation

- [Architecture](architecture.md) - System design and workflow
- [Components](components.md) - Service components and modules
- [API Usage](api_usage.md) - REST API and programmatic usage
- [UI Guide](ui_guide.md) - Web interface documentation
- [Future Enhancements](future_enhancements.md) - Improvement suggestions
