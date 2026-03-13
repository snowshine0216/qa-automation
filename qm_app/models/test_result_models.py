from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from typing import Dict, Any, TYPE_CHECKING
from datetime import datetime

if TYPE_CHECKING:
    from django.db.models import QuerySet


class TestResult(models.Model):
    id = models.AutoField(primary_key=True)
    test_suite = models.CharField(max_length=255)
    mismatch_cnt = models.IntegerField(default=0)  # type: ignore[arg-type]
    crash_cnt = models.IntegerField(default=0)  # type: ignore[arg-type]
    total_cnt = models.IntegerField(default=0)  # type: ignore[arg-type]
    errors = models.JSONField(default=list)
    test_timestamp = models.DateTimeField()
    defects = models.JSONField(default=list)
    baseline_update = models.BooleanField(default=False)  # type: ignore[arg-type]
    platform = models.CharField(max_length=255, default='android')
    create_timestamp = models.DateTimeField(auto_now_add=True)
    update_timestamp = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'qm_app_test_result'
        verbose_name = 'Test Result'
        verbose_name_plural = 'Test Results'
        ordering = ['-test_timestamp']
        indexes = [
            models.Index(fields=['test_suite', 'platform']),
            models.Index(fields=['platform', 'test_timestamp']),
            models.Index(fields=['test_suite', 'test_timestamp', 'platform']),
        ]

    def __str__(self) -> str:
        """Return a string representation of the test result."""
        if isinstance(self.test_timestamp, datetime):
            return f"{self.test_suite} - {self.test_timestamp.strftime('%Y-%m-%d %H:%M')}"
        return f"{self.test_suite} - No timestamp"

    def clean(self) -> None:
        """Validate the model data before saving."""
        super().clean()

        # Convert field values to integers for validation
        total_cnt_val: int = int(self.total_cnt)  # type: ignore[arg-type]
        mismatch_cnt_val: int = int(self.mismatch_cnt)  # type: ignore[arg-type]
        crash_cnt_val: int = int(self.crash_cnt)  # type: ignore[arg-type]

        # Validate total count consistency
        if total_cnt_val < (mismatch_cnt_val + crash_cnt_val):
            raise ValidationError(
                "Total count cannot be less than the sum of mismatch and crash counts"
            )

        # Validate non-negative counts
        if mismatch_cnt_val < 0 or crash_cnt_val < 0 or total_cnt_val < 0:
            raise ValidationError("Counts cannot be negative")

        # Validate test timestamp is not in the future
        if self.test_timestamp and self.test_timestamp > timezone.now():
            raise ValidationError("Test timestamp cannot be in the future")

    def save(self, *args, **kwargs) -> None:
        """Override save to add validation and auto-timestamp updates."""
        self.full_clean()
        super().save(*args, **kwargs)

    # @property
    # def success_cnt(self) -> int:
    #     """Calculate the number of successful tests."""
    #     return max(0, int(self.total_cnt) - int(self.mismatch_cnt) - int(self.crash_cnt))

    @property
    def failure_cnt(self) -> int:
        """Calculate the total number of failed tests."""
        mismatch_val: int = int(self.mismatch_cnt)  # type: ignore[arg-type]
        crash_val: int = int(self.crash_cnt)  # type: ignore[arg-type]
        return mismatch_val + crash_val

    # @property
    # def success_rate(self) -> float:
    #     """Calculate the success rate as a percentage."""
    #     if int(self.total_cnt) == 0:
    #         return 0.0
    #     return round((self.success_cnt / int(self.total_cnt)) * 100, 2)

    # @property
    # def failure_rate(self) -> float:
    #     """Calculate the failure rate as a percentage."""
    #     if int(self.total_cnt) == 0:
    #         return 0.0
    #     return round((self.failure_cnt / int(self.total_cnt)) * 100, 2)

    # @property
    # def mismatch_rate(self) -> float:
    #     """Calculate the mismatch rate as a percentage."""
    #     if int(self.total_cnt) == 0:
    #         return 0.0
    #     return round((int(self.mismatch_cnt) / int(self.total_cnt)) * 100, 2)

    # @property
    # def crash_rate(self) -> float:
    #     """Calculate the crash rate as a percentage."""
    #     if int(self.total_cnt) == 0:
    #         return 0.0
    #     return round((int(self.crash_cnt) / int(self.total_cnt)) * 100, 2)

    @property
    def status(self) -> str:
        """Determine the overall test status."""
        crash_val: int = int(self.crash_cnt)  # type: ignore[arg-type]
        mismatch_val: int = int(self.mismatch_cnt)  # type: ignore[arg-type]
        total_val: int = int(self.total_cnt)  # type: ignore[arg-type]
        if crash_val > 0:
            return "CRASH"
        elif mismatch_val > 0:
            return "MISMATCH"
        elif total_val == 0:
            return "NO_TESTS"
        else:
            return "PASS"

    # @property
    # def is_critical(self) -> bool:
    #     """Determine if the test result indicates critical issues."""
    #     return int(self.crash_cnt) > 0 or self.failure_rate > 50

    # @property
    # def issue_summary(self) -> Dict[str, Any]:
    #     """Extract a summary from the issue JSON field."""
    #     if not self.issue:
    #         return {}

    #     try:
    #         if isinstance(self.issue, str):
    #             issue_data = json.loads(self.issue)
    #         else:
    #             issue_data = self.issue

    #         return {
    #             'has_issues': bool(issue_data),
    #             'issue_count': len(issue_data) if isinstance(issue_data, (list, dict)) else 0,
    #             'issue_types': list(issue_data.keys()) if isinstance(issue_data, dict) else []
    #         }
    #     except (json.JSONDecodeError, TypeError):
    #         return {'has_issues': False, 'error': 'Invalid JSON format'}

    # def get_test_duration(self, reference_timestamp: Optional[timezone.datetime] = None) -> Optional[float]:
    #     """Calculate test duration in seconds if reference timestamp is provided."""
    #     if not reference_timestamp or not self.test_timestamp:
    #         return None

    #     if self.test_timestamp > reference_timestamp:
    #         return None

    #     return (reference_timestamp - self.test_timestamp).total_seconds()

    def to_dict(self) -> Dict[str, Any]:
        """Convert the model instance to a dictionary."""
        return {
            'id': self.id,
            'test_suite': self.test_suite,
            'mismatch_cnt': self.mismatch_cnt,
            'crash_cnt': self.crash_cnt,
            'total_cnt': self.total_cnt,
            'failure_cnt': self.failure_cnt,
            'status': self.status,
            'test_timestamp': self.test_timestamp.isoformat() if isinstance(self.test_timestamp, datetime) else str(self.test_timestamp),
            'errors': self.errors,
            'defects': self.defects,
            'platform': self.platform,
            'baseline_update': self.baseline_update,
            'create_timestamp': self.create_timestamp.isoformat() if isinstance(self.create_timestamp, datetime) else str(self.create_timestamp),
            'update_timestamp': self.update_timestamp.isoformat() if isinstance(self.update_timestamp, datetime) else str(self.update_timestamp),
        }

    @classmethod
    def get_test_suite_summary(cls, test_suite: str, platform: str = 'android', days: int = 30) -> Dict[str, Any]:
        """Get summary statistics for a specific test suite over a time period."""
        from django.utils import timezone
        from django.db.models import Avg, Count, Max, Min

        cutoff_date = timezone.now() - timezone.timedelta(days=days)
        queryset = cls.objects.filter(  # type: ignore[attr-defined]
            test_suite=test_suite,
            platform=platform,
            test_timestamp__gte=cutoff_date
        )

        if not queryset.exists():
            return {
                'test_suite': test_suite,
                'total_runs': 0,
                'avg_success_rate': 0,
                'avg_failure_rate': 0,
                'total_crashes': 0,
                'total_mismatches': 0,
                'last_run': None,
                'status_trend': {}
            }

        # Calculate aggregated statistics
        stats = queryset.aggregate(
            total_runs=Count('id'),
            avg_total_cnt=Avg('total_cnt'),
            avg_mismatch_cnt=Avg('mismatch_cnt'),
            avg_crash_cnt=Avg('crash_cnt'),
            last_run=Max('test_timestamp'),
            first_run=Min('test_timestamp')
        )

        # Calculate average success rate
        total_tests = queryset.aggregate(
            total_tests=Avg('total_cnt')
        )['total_tests'] or 0

        total_failures = queryset.aggregate(
            total_failures=Avg(models.F('mismatch_cnt') + models.F('crash_cnt'))
        )['total_failures'] or 0

        avg_success_rate = 0
        if total_tests > 0:
            avg_success_rate = round(((total_tests - total_failures) / total_tests) * 100, 2)

        # Get status distribution
        status_counts = {}
        for result in queryset:
            status = result.status
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            'test_suite': test_suite,
            'total_runs': stats['total_runs'],
            'avg_success_rate': avg_success_rate,
            'avg_failure_rate': round(100 - avg_success_rate, 2),
            'total_crashes': queryset.aggregate(total_crashes=Avg('crash_cnt'))['total_crashes'] or 0,
            'total_mismatches': queryset.aggregate(total_mismatches=Avg('mismatch_cnt'))['total_mismatches'] or 0,
            'last_run': stats['last_run'],
            'first_run': stats['first_run'],
            'status_trend': status_counts
        }

    @classmethod
    def get_critical_tests(cls, platform: str = 'android', days: int = 7) -> 'QuerySet':
        """Get test results with critical issues from the last N days."""
        from django.utils import timezone

        cutoff_date = timezone.now() - timezone.timedelta(days=days)
        return cls.objects.filter(  # type: ignore[attr-defined]
            platform=platform,
            test_timestamp__gte=cutoff_date
        ).filter(
            models.Q(crash_cnt__gt=0)
            | models.Q(mismatch_cnt__gt=models.F('total_cnt') * 0.5)
        ).order_by('-test_timestamp')

    def __repr__(self) -> str:
        """Return a detailed string representation for debugging."""
        return (
            f"TestResult(id={self.id}, "
            f"test_suite='{self.test_suite}', "
            f"status='{self.status}', "
            f"platform='{self.platform}', "
            f"timestamp={self.test_timestamp})"
        )
