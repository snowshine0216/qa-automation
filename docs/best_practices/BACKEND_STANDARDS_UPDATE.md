# Backend Standards Update Summary

**Date**: November 24, 2025  
**Purpose**: Standardize backend development practices based on code review findings from Visual Diff Service

## Overview

This document summarizes the updates made to the backend development standards for the qanalyst Django project. These updates were derived from critical code quality issues identified in the Visual Diff Service implementation and industry best practices.

## Files Updated

### 1. `.cursor/rules/django-conventions.mdc`
Added comprehensive sections on:
- Background processing best practices (Celery vs Threading)
- Task state management (Redis vs in-memory)
- Request validation (DRF serializers)
- Security patterns (SSRF prevention, rate limiting)
- Caching strategies (multi-tier caching)
- Retry logic (exponential backoff)
- Query optimization (N+1 prevention, bulk operations)

### 2. `.cursor/rules/async-patterns.mdc`
Enhanced with:
- Proper async/await patterns
- Batch processing with concurrency control
- WebSocket integration for real-time updates
- Background task patterns (Celery)
- Error handling in async code
- Resource management with context managers
- Performance optimization patterns

### 3. `.cursor/rules/development-workflow.mdc`
Updated service development section with:
- Reference to BACKEND_BEST_PRACTICES.md
- Critical requirements checklist
- Service development checklist

### 4. `.cursor/rules/BACKEND_BEST_PRACTICES.md` (NEW)
Comprehensive guide covering:
- Background processing (with examples)
- Task state management
- Request validation
- Security (SSRF prevention, rate limiting)
- Caching strategy
- Retry logic
- Query optimization
- Async patterns
- Implementation checklist

## Key Standards Established

### 1. Background Processing

**Standard**: All background tasks MUST use Celery or Django-Q task queues.

**Rationale**: 
- Threading creates resource leaks and lacks proper task management
- Task queues provide monitoring, retry, and distributed processing
- Celery tasks persist across server restarts

**Impact**: 
- Visual Diff Service threading implementation should be migrated to Celery
- All future background tasks must use task queues

### 2. Task State Management

**Standard**: Task state MUST be stored in Redis/Django cache, never in module-level variables.

**Rationale**:
- Module-level variables are lost on restart
- Not shared across multiple workers/processes
- No automatic TTL management

**Impact**:
- Current `_task_results` and `_task_status` dictionaries in Visual Diff Service should be replaced with Redis-backed storage
- All future task state must use cache with TTL

### 3. Request Validation

**Standard**: All API endpoints MUST use Django REST Framework serializers for input validation.

**Rationale**:
- Consistent validation logic
- Type safety and coercion
- Self-documenting API
- Comprehensive error messages

**Impact**:
- All new API endpoints must include serializer definitions
- Existing endpoints should be gradually migrated

### 4. Security

**Standard**: 
- All external URLs MUST be validated against whitelist
- All expensive/public endpoints MUST have rate limiting

**Rationale**:
- Prevent SSRF attacks
- Prevent abuse and resource exhaustion
- Protect internal network

**Impact**:
- Image proxy and similar endpoints must implement URL validation
- Analysis endpoints must have rate limiting

### 5. Caching Strategy

**Standard**: Implement multi-tier caching (L1: Memory, L2: Redis, L3: Database) where appropriate.

**Rationale**:
- Optimal performance for hot data
- Graceful degradation on cache failure
- Shared cache across workers

**Impact**:
- Frequently accessed data should use multi-tier caching
- Cache invalidation strategy must be defined

### 6. Retry Logic

**Standard**: All external API calls MUST use retry service with exponential backoff.

**Rationale**:
- Consistent retry behavior
- Prevents thundering herd problem
- Configurable per operation

**Impact**:
- All services making external calls must use `@with_retry` decorator
- Retry parameters should be tuned per service

### 7. Query Optimization

**Standard**: 
- Use `select_related()` and `prefetch_related()` for foreign key optimization
- Use `bulk_create()` and `bulk_update()` for batch operations
- Never allow N+1 queries

**Rationale**:
- Dramatic performance improvement (100-1000x for large datasets)
- Reduced database load
- Better scalability

**Impact**:
- All ORM queries should be reviewed for N+1 issues
- Bulk operations should be used for batch inserts/updates

### 8. Async Patterns

**Standard**: Use `asyncio.gather()` with semaphore for parallel operations.

**Rationale**:
- Maximize concurrency while controlling resource usage
- Proper error handling with `return_exceptions=True`
- Significant performance improvement for I/O bound operations

**Impact**:
- Image processing and API calls should use batch processing
- Concurrency limits should be configured per service

## Migration Path

### Immediate Actions (High Priority)

1. **Visual Diff Service**:
   - Migrate threading to Celery tasks
   - Replace module-level state with Redis storage
   - Add DRF serializers for validation
   - Implement URL validation and rate limiting

2. **All Services**:
   - Add rate limiting to expensive endpoints
   - Review for N+1 query issues
   - Add retry logic to external API calls

### Medium-Term Actions

1. **Standardization**:
   - Create reusable serializers for common patterns
   - Implement base classes for services
   - Add monitoring for task queues

2. **Documentation**:
   - Document all API endpoints
   - Create service implementation templates
   - Add inline code examples

### Long-Term Actions

1. **Infrastructure**:
   - Set up Celery monitoring (Flower)
   - Implement WebSocket support for real-time updates
   - Add API documentation (Swagger/ReDoc)

2. **Testing**:
   - Add integration tests for task queues
   - Add load tests for rate limiting
   - Add security tests for SSRF prevention

## Code Review Checklist

All code reviews should verify:

- [ ] No `threading.Thread` usage for background tasks
- [ ] No module-level state storage
- [ ] DRF serializers used for validation
- [ ] External URLs validated
- [ ] Rate limiting on expensive endpoints
- [ ] Cache strategy defined
- [ ] Retry logic implemented
- [ ] No N+1 queries
- [ ] Async operations properly batched
- [ ] Error handling comprehensive
- [ ] Tests added
- [ ] Documentation updated

## Enforcement

These standards are:
- **Mandatory** for all new code
- **Recommended** for existing code during refactoring
- **Enforced** during code reviews

Exceptions must be:
- Documented with clear rationale
- Approved by technical lead
- Added to technical debt tracker

## Benefits

Following these standards will result in:

1. **Better Performance**:
   - Faster response times through proper caching
   - Better scalability through query optimization
   - Efficient resource usage through batch processing

2. **Better Reliability**:
   - Proper task management prevents data loss
   - Retry logic handles transient failures
   - Rate limiting prevents service degradation

3. **Better Security**:
   - SSRF prevention protects internal network
   - Input validation prevents injection attacks
   - Rate limiting prevents abuse

4. **Better Maintainability**:
   - Consistent patterns across codebase
   - Self-documenting code with serializers
   - Easier debugging with proper logging

5. **Better Developer Experience**:
   - Clear guidelines reduce decision fatigue
   - Examples accelerate development
   - Standards prevent common pitfalls

## References

- **Visual Diff Future Enhancements**: `qm_app/services/visual_diff/docs/future_enhancements.md`
- **Backend Best Practices**: `.cursor/rules/BACKEND_BEST_PRACTICES.md`
- **Django Conventions**: `.cursor/rules/django-conventions.mdc`
- **Async Patterns**: `.cursor/rules/async-patterns.mdc`
- **Development Workflow**: `.cursor/rules/development-workflow.mdc`

## Questions or Feedback?

If you have questions, suggestions, or concerns about these standards:

1. Review the documentation in `.cursor/rules/`
2. Check existing service implementations for examples
3. Discuss with the team during code review
4. Propose changes through pull request

## Conclusion

These standards represent a significant improvement in code quality, security, and performance. By following these guidelines, we ensure that the qanalyst platform remains maintainable, scalable, and secure as it grows.

**Remember**: These are not just guidelines—they are requirements for production code quality.

---

**Document Version**: 1.0  
**Last Updated**: November 24, 2025  
**Next Review**: Quarterly or as needed

