from django.db import models


class StepsInfo(models.Model):
    """Model for storing test case step information"""
    id = models.AutoField(primary_key=True)
    step_index = models.IntegerField()
    input = models.TextField()
    expected_result = models.TextField()
    test_case = models.ForeignKey(
        'TestCaseInfo', on_delete=models.CASCADE, related_name='test_steps')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['step_index']

    def __str__(self):
        return f"Step {self.step_index} for {self.test_case.name}"


class TestCaseInfo(models.Model):
    """Model for storing Rally test case information"""
    TEST_CASE_STATUS = (
        ('draft', 'Draft'),
        ('ready', 'Ready'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('blocked', 'Blocked')
    )

    TEST_CASE_METHOD = (
        ('manual', 'Manual'),
        ('automated', 'Automated'),
        ('mixed', 'Mixed')
    )

    id = models.AutoField(primary_key=True)
    rally_id = models.CharField(
        max_length=50, unique=True, help_text="Rally FormattedID")  # FormattedID
    creation_date = models.DateTimeField()
    object_id = models.CharField(max_length=50, unique=True)
    created_by = models.TextField()
    owner = models.TextField()
    name = models.TextField()
    description = models.TextField(blank=True, null=True)
    project = models.TextField()
    method = models.CharField(max_length=20, choices=TEST_CASE_METHOD)
    type = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=TEST_CASE_STATUS)
    automation_link = models.URLField(blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    link = models.URLField(blank=True, null=True)
    test_folder_name = models.TextField(blank=True, null=True)
    test_folder_ref = models.URLField(blank=True, null=True)
    work_product_name = models.TextField(blank=True, null=True)
    work_product_ref = models.URLField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.rally_id} - {self.name}"

    def get_steps_count(self):
        return self.test_steps.count()


class DefectSuitesInfo(models.Model):
    """Model for storing Rally defect suite information"""
    id = models.AutoField(primary_key=True)
    rally_id = models.CharField(max_length=50, unique=True)  # FormattedID
    creation_date = models.DateTimeField()
    object_id = models.CharField(max_length=50, unique=True)
    name = models.TextField()
    ref = models.URLField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.rally_id} - {self.name}"


class DefectInfo(models.Model):
    """Model for storing Rally defect information"""
    PRIORITY_CHOICES = (
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low')
    )

    SEVERITY_CHOICES = (
        ('critical', 'Critical'),
        ('major', 'Major'),
        ('minor', 'Minor'),
        ('trivial', 'Trivial')
    )

    RESOLUTION_CHOICES = (
        ('fixed', 'Fixed'),
        ('wont_fix', "Won't Fix"),
        ('duplicate', 'Duplicate'),
        ('cannot_reproduce', 'Cannot Reproduce'),
        ('not_a_bug', 'Not a Bug')
    )

    STATE_CHOICES = (
        ('submitted', 'Submitted'),
        ('open', 'Open'),
        ('fixed', 'Fixed'),
        ('closed', 'Closed')
    )

    id = models.AutoField(primary_key=True)
    ref = models.URLField()
    object_id = models.CharField(max_length=50, unique=True, blank=True, null=True)
    rally_id = models.CharField(max_length=50, unique=True)  # FormattedID
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    owner = models.CharField(max_length=255, blank=True, null=True)
    project = models.CharField(max_length=255, blank=True, null=True)
    regression = models.CharField(max_length=255, blank=True, null=True)
    creation_date = models.DateTimeField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    resolution = models.CharField(max_length=20, choices=RESOLUTION_CHOICES)
    state = models.CharField(max_length=20, choices=STATE_CHOICES)
    submitted_by = models.CharField(max_length=255, blank=True, null=True)
    issue_category = models.CharField(max_length=255, blank=True, null=True)
    customer_escalation = models.BooleanField(default=False)
    production_release = models.CharField(max_length=255, blank=True, null=True)
    qa_testplan = models.TextField(blank=True, null=True)
    se_design = models.TextField(blank=True, null=True)
    qa_owner = models.CharField(max_length=255, blank=True, null=True)
    se_owner = models.CharField(max_length=255, blank=True, null=True)
    duplicate = models.CharField(max_length=255, blank=True, null=True)
    finding_source = models.CharField(max_length=255, blank=True, null=True)
    tags = models.CharField(max_length=255, blank=True, null=True)
    discussion = models.TextField(blank=True, null=True)
    salesforce_case = models.CharField(max_length=255, blank=True, null=True)   
    servicenow_case = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.rally_id} - {self.name}"

    def get_test_cases_count(self):
        return self.test_case_links.count()

    def get_defect_suites_count(self):
        return self.defect_suite_links.count()
    
    def to_dict(self):
        """Convert defect object to dictionary format"""
        return {
            'ref': self.ref,
            'object_id': self.object_id,
            'rally_id': self.rally_id,
            'name': self.name,
            'description': self.description,
            'owner': self.owner,
            'project': self.project,
            'regression': self.regression,
            'creation_date': self.creation_date if self.creation_date else None,
            'priority': self.priority,
            'severity': self.severity,
            'resolution': self.resolution,
            'state': self.state,
            'submitted_by': self.submitted_by,
            'issue_category': self.issue_category,
            'customer_escalation': self.customer_escalation,
            'production_release': self.production_release,
            'qa_testplan': self.qa_testplan,
            'se_design': self.se_design,
            'qa_owner': self.qa_owner,
            'se_owner': self.se_owner,
            'duplicate': self.duplicate,
            'finding_source': self.finding_source,
            'tags': self.tags,
            'discussion': self.discussion,
            'salesforce_case': self.salesforce_case,
            'servicenow_case': self.servicenow_case,
            'created_at': self.created_at if self.created_at else None,
            'updated_at': self.updated_at if self.updated_at else None,
            'test_cases_count': self.get_test_cases_count(),
            'defect_suites_count': self.get_defect_suites_count()
        }


class DefectTestCaseLink(models.Model):
    """Model for storing many-to-many relationship between defects and test cases"""
    defect = models.ForeignKey(
        DefectInfo, on_delete=models.CASCADE, related_name='test_case_links')
    test_case = models.ForeignKey(
        TestCaseInfo, on_delete=models.CASCADE, related_name='defect_links')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('defect', 'test_case')


class DefectSuiteLink(models.Model):
    """Model for storing many-to-many relationship between defects and defect suites"""
    defect = models.ForeignKey(
        DefectInfo, on_delete=models.CASCADE, related_name='defect_suite_links')
    defect_suite = models.ForeignKey(
        DefectSuitesInfo, on_delete=models.CASCADE, related_name='defect_links')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('defect', 'defect_suite')
