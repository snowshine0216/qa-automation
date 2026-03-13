# Backend Best Practices Summary

This document summarizes the critical backend best practices that must be followed in the qanalyst Django project. These practices are derived from code review findings and industry standards.

## Table of Contents
1. [Background Processing](#background-processing)
2. [Task State Management](#task-state-management)
3. [Request Validation](#request-validation)
4. [Security](#security)
5. [Caching Strategy](#caching-strategy)
6. [Retry Logic](#retry-logic)
7. [Query Optimization](#query-optimization)
8. [Async Patterns](#async-patterns)

---

## Background Processing

### ❌ NEVER Do This
```python
# Using threading.Thread for background tasks
import threading

def run_analysis():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    result = loop.run_until_complete(analyzer.analyze())
    loop.close()

thread = threading.Thread(target=run_analysis)
thread.daemon = True  # Dangerous: killed on shutdown
thread.start()
```

**Problems**:
- Creates new event loop per request (resource intensive)
- Daemon threads can be killed mid-execution
- No task management or monitoring
- Difficult to cancel or monitor progress
- Not scalable across multiple workers

### ✅ Always Do This
```python
# Using Celery for proper task queue management
from celery import shared_task

@shared_task(bind=True)
def analyze_task(self, jenkins_url, credentials, options):
    """Proper async task with Celery"""
    async def run():
        async with VisualDiffAnalyzer(...) as analyzer:
            # Update task state for progress tracking
            self.update_state(
                state='PROGRESS',
                meta={'progress': 0, 'message': 'Starting analysis'}
            )
            return await analyzer.analyze()
    
    return asyncio.run(run())

# Usage
task = analyze_task.delay(jenkins_url, credentials, options)
task_id = task.id  # Proper task ID from Celery
```

**Benefits**:
- Proper task queue management
- Task cancellation support
- Built-in retry logic
- Distributed processing capability
- State persistence across server restarts
- Monitoring and observability

---

## Task State Management

### ❌ NEVER Do This
```python
# Module-level dictionaries for task state
_task_results = {}  # Lost on server restart
_task_status = {}   # Not shared across workers

def store_result(task_id, result):
    _task_results[task_id] = result  # Memory leak potential
```

**Problems**:
- Lost on server restart
- Not shared across multiple workers/processes
- Memory leak potential (no cleanup)
- No TTL management
- No distributed access

### ✅ Always Do This
```python
# Redis/Django cache for persistent task state
from django.core.cache import cache
from datetime import timedelta

class TaskStatusManager:
    """Centralized task status management with TTL"""
    TTL = timedelta(hours=1)
    
    @staticmethod
    def store_status(task_id, status_data):
        cache.set(
            f'task_status:{task_id}',
            status_data,
            timeout=int(TaskStatusManager.TTL.total_seconds())
        )
    
    @staticmethod
    def get_status(task_id):
        return cache.get(f'task_status:{task_id}')
    
    @staticmethod
    def delete_status(task_id):
        cache.delete(f'task_status:{task_id}')
```

**Benefits**:
- Persistent across restarts
- Shared across all workers
- Automatic TTL management
- Distributed access
- Redis-backed for performance

---

## Request Validation

### ❌ NEVER Do This
```python
# Manual validation (incomplete, error-prone)
jenkins_url = data.get('jenkins_url')
if not jenkins_url:
    return JsonResponse({'error': 'jenkins_url is required'}, status=400)

max_jobs = data.get('max_jobs', 10)
# No type checking, no range validation
```

**Problems**:
- Incomplete validation
- Error-prone manual checks
- No type coercion
- No cross-field validation
- Inconsistent error messages

### ✅ Always Do This
```python
# Django REST Framework serializers
from rest_framework import serializers

class AnalysisRequestSerializer(serializers.Serializer):
    jenkins_url = serializers.URLField(required=True)
    username = serializers.CharField(required=False, allow_blank=True)
    api_token = serializers.CharField(required=False, allow_blank=True)
    max_jobs = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=100,
        default=10
    )
    use_db = serializers.BooleanField(default=True)
    force_refresh = serializers.BooleanField(default=False)
    
    def validate_jenkins_url(self, value):
        """Custom URL validation"""
        if not value.startswith(('http://', 'https://')):
            raise serializers.ValidationError(
                "URL must start with http:// or https://"
            )
        return value
    
    def validate(self, data):
        """Cross-field validation"""
        if data.get('username') and not data.get('api_token'):
            raise serializers.ValidationError(
                "api_token required when username provided"
            )
        return data

# Usage in view
serializer = AnalysisRequestSerializer(data=request.data)
if serializer.is_valid():
    validated_data = serializer.validated_data
    # Process with clean, validated data
else:
    return JsonResponse(serializer.errors, status=400)
```

**Benefits**:
- Comprehensive validation
- Type safety and coercion
- Range and format validation
- Cross-field validation
- Consistent error messages
- Self-documenting API

---

## Security

### URL Validation (SSRF Prevention)

### ❌ NEVER Do This
```python
# No URL validation (SSRF vulnerability)
url = request.GET.get('url')
response = requests.get(url, auth=auth, timeout=30)  # Dangerous!
```

**Security Risk**: Can be exploited to scan internal network, access private resources, or perform SSRF attacks.

### ✅ Always Do This
```python
from urllib.parse import urlparse
import ipaddress

ALLOWED_DOMAINS = [
    'jenkins.example.com',
    'ci-master.labs.microstrategy.com'
]

def is_safe_url(url):
    """Validate URL is safe to fetch (prevents SSRF)"""
    try:
        parsed = urlparse(url)
        
        # Check protocol
        if parsed.scheme not in ['http', 'https']:
            return False
        
        # Check domain whitelist
        if not any(domain in parsed.netloc for domain in ALLOWED_DOMAINS):
            return False
        
        # Prevent SSRF to internal IPs
        try:
            ip = ipaddress.ip_address(parsed.hostname)
            if ip.is_private or ip.is_loopback:
                return False
        except ValueError:
            pass  # Not an IP, domain name is OK
        
        return True
    except Exception:
        return False

def image_proxy(request):
    """Secure image proxy with URL validation"""
    url = request.GET.get('url')
    
    if not is_safe_url(url):
        return HttpResponse('Forbidden URL', status=403)
    
    # Safe to fetch
    response = requests.get(url, auth=auth, timeout=30)
    return HttpResponse(
        response.content,
        content_type=response.headers['Content-Type']
    )
```

### Rate Limiting

### ❌ NEVER Do This
```python
# No rate limiting (vulnerable to abuse)
def analysis_view(request):
    # Anyone can spam requests
    result = perform_expensive_operation()
    return JsonResponse(result)
```

### ✅ Always Do This
```python
from django.core.cache import cache
from functools import wraps

def rate_limit(max_requests=10, window=60):
    """Decorator for rate limiting"""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            # Use IP address as key
            key = f"rate_limit:{request.META.get('REMOTE_ADDR')}"
            
            # Get current count
            count = cache.get(key, 0)
            
            if count >= max_requests:
                return HttpResponse('Rate limit exceeded', status=429)
            
            # Increment counter with window expiry
            cache.set(key, count + 1, window)
            
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator

@rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
def visual_diff_analysis_view(request):
    """Rate-limited analysis endpoint"""
    # Protected from abuse
    result = perform_expensive_operation()
    return JsonResponse(result)
```

---

## Caching Strategy

### Multi-Tier Caching

### ❌ NEVER Do This
```python
# Simple single-tier caching
def get_data(key):
    value = cache.get(key)
    if not value:
        value = expensive_db_query()
        cache.set(key, value)
    return value
```

**Problems**:
- Single point of failure
- No fallback strategy
- Inefficient for frequently accessed data

### ✅ Always Do This
```python
from django.core.cache import cache
from qm_app.services.cache_service import safe_cache_get, safe_cache_set

class CacheManager:
    """Multi-tier cache manager with fallback"""
    
    # Cache TTLs
    L1_TTL = 300      # 5 minutes (in-memory)
    L2_TTL = 3600     # 1 hour (Redis)
    L3_TTL = 86400    # 24 hours (Database)
    
    def __init__(self):
        self.l1_cache = {}  # In-memory (process-local, fastest)
    
    async def get(self, key):
        """Get from cache with fallback hierarchy"""
        # L1: Memory (fastest, process-local)
        if key in self.l1_cache:
            return self.l1_cache[key]
        
        # L2: Redis (shared across workers)
        value = safe_cache_get(key)
        if value:
            self.l1_cache[key] = value  # Promote to L1
            return value
        
        # L3: Database (persistent)
        value = await self._get_from_db(key)
        if value:
            safe_cache_set(key, value, self.L2_TTL)  # Promote to L2
            self.l1_cache[key] = value  # Promote to L1
            return value
        
        return None
    
    async def set(self, key, value, ttl=3600):
        """Set in all cache tiers"""
        self.l1_cache[key] = value
        safe_cache_set(key, value, ttl)
        await self._save_to_db(key, value)
    
    def invalidate(self, key):
        """Invalidate across all tiers"""
        self.l1_cache.pop(key, None)
        cache.delete(key)
        # Database entries expire naturally via TTL
```

**Benefits**:
- Fast access for hot data (L1)
- Shared cache across workers (L2)
- Persistent fallback (L3)
- Graceful degradation
- Automatic promotion/demotion

---

## Retry Logic

### ❌ NEVER Do This
```python
# Manual retry logic (inconsistent, error-prone)
def fetch_data(url):
    for i in range(3):
        try:
            response = requests.get(url)
            return response.json()
        except:
            if i == 2:
                raise
            time.sleep(1)
```

**Problems**:
- Inconsistent retry logic
- No exponential backoff
- Poor exception handling
- Fixed delay (thundering herd)

### ✅ Always Do This
```python
from qm_app.services.retry_service import with_retry
import aiohttp

class ExternalApiService:
    """Service with proper retry logic"""
    
    @with_retry(
        max_attempts=3,
        delay=1.0,
        backoff=2.0,  # Exponential backoff
        exceptions=(aiohttp.ClientError, TimeoutError)
    )
    async def fetch_data(self, url):
        """Fetch data with exponential backoff retry"""
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=30) as response:
                response.raise_for_status()
                return await response.json()
```

**Retry Schedule**:
- Attempt 1: Immediate
- Attempt 2: Wait 1.0 seconds
- Attempt 3: Wait 2.0 seconds (1.0 * 2^1)
- Attempt 4: Wait 4.0 seconds (1.0 * 2^2)

**Benefits**:
- Consistent retry behavior
- Exponential backoff prevents thundering herd
- Configurable per operation
- Proper exception handling
- Logging and monitoring

---

## Query Optimization

### Avoid N+1 Queries

### ❌ NEVER Do This
```python
# N+1 query problem (1 + N queries)
analyses = Analysis.objects.all()  # 1 query
for analysis in analyses:
    # N queries (one per iteration)
    image = VisualDiffAnalysis.objects.get(image_url=analysis.image_url)
    job = Job.objects.get(id=analysis.job_id)
    # Process data
```

**Problems**:
- Executes N+1 database queries
- Extremely slow for large datasets
- Unnecessary database load

### ✅ Always Do This
```python
# Solution 1: Bulk query with dictionary lookup
image_urls = [a.image_url for a in analyses]
image_data_map = {
    img.image_url: img
    for img in VisualDiffAnalysis.objects.filter(image_url__in=image_urls)
}

for analysis in analyses:
    image_data = image_data_map.get(analysis.image_url)
    # Process data

# Solution 2: select_related for foreign keys (JOIN)
analyses = Analysis.objects.select_related('job', 'user').all()
# All foreign key data loaded in single query

# Solution 3: prefetch_related for many-to-many
analyses = Analysis.objects.prefetch_related('categories', 'tags').all()
# Related objects loaded efficiently
```

### Bulk Operations

### ❌ NEVER Do This
```python
# Individual saves (N database calls)
for item in items:
    obj = Model(field1=item['f1'], field2=item['f2'])
    obj.save()  # Individual INSERT

# Individual updates (N database calls)
objs = Model.objects.filter(status='pending')
for obj in objs:
    obj.status = 'processed'
    obj.save()  # Individual UPDATE
```

### ✅ Always Do This
```python
# Bulk create (1 database call)
Model.objects.bulk_create([
    Model(field1=item['f1'], field2=item['f2'])
    for item in items
], batch_size=1000)  # Process in batches

# Bulk update (1 database call)
objs = Model.objects.filter(status='pending')
for obj in objs:
    obj.status = 'processed'
Model.objects.bulk_update(objs, ['status'], batch_size=1000)
```

**Performance Impact**:
- 100 items: ~100x faster with bulk operations
- 1000 items: ~1000x faster with bulk operations

---

## Async Patterns

### Batch Processing

### ❌ NEVER Do This
```python
# Sequential processing (slow)
results = []
for url in image_urls:
    data = await fetch_image(url)  # One at a time
    results.append(data)
```

### ✅ Always Do This
```python
import aiohttp
from asyncio import Semaphore, gather

class BatchImageProcessor:
    """Batch process images with concurrency control"""
    
    def __init__(self, max_concurrent=50):
        self.semaphore = Semaphore(max_concurrent)
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(limit=100)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()
    
    async def process_batch(self, image_urls):
        """Process multiple images concurrently"""
        tasks = [self._process_one(url) for url in image_urls]
        return await gather(*tasks, return_exceptions=True)
    
    async def _process_one(self, url):
        """Process single image with semaphore"""
        async with self.semaphore:
            async with self.session.get(url) as response:
                data = await response.read()
                return base64.b64encode(data).decode()

# Usage
async with BatchImageProcessor(max_concurrent=50) as processor:
    results = await processor.process_batch(image_urls)
```

**Performance**:
- 100 images sequentially: ~100 seconds (1s each)
- 100 images with 50 concurrent: ~2 seconds (50x speedup)

---

## Implementation Checklist

When implementing new features, ensure:

- [ ] **Background Tasks**: Use Celery/Django-Q, not threading
- [ ] **Task State**: Store in Redis/cache, not module-level variables
- [ ] **Input Validation**: Use DRF serializers for all API endpoints
- [ ] **URL Validation**: Whitelist domains, check for SSRF
- [ ] **Rate Limiting**: Apply to all expensive/public endpoints
- [ ] **Caching**: Implement multi-tier caching where appropriate
- [ ] **Retry Logic**: Use retry service for external API calls
- [ ] **Query Optimization**: Use select_related/prefetch_related/bulk operations
- [ ] **Async Patterns**: Use gather for parallel operations with semaphore
- [ ] **Error Handling**: Proper exception handling and logging
- [ ] **Documentation**: Update API docs and inline comments
- [ ] **Testing**: Add unit and integration tests

---

## Additional Resources

- **Django Best Practices**: https://docs.djangoproject.com/en/5.1/
- **DRF Serializers**: https://www.django-rest-framework.org/api-guide/serializers/
- **Celery Documentation**: https://docs.celeryproject.org/
- **Async Python**: https://docs.python.org/3/library/asyncio.html
- **OWASP Security**: https://owasp.org/www-project-top-ten/

---

## Questions or Concerns?

If you have questions about any of these best practices or need clarification on implementation details, please:

1. Review the existing service implementations in `qm_app/services/`
2. Check the cursor rules in `.cursor/rules/`
3. Consult with the team lead

Remember: **Security, performance, and maintainability are not optional extras—they are fundamental requirements.**

