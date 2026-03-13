from django.db import models
from qm_app.utils.timezone_utils import make_aware_if_naive


class LUResultCategory(models.Model):
    """
    Lookup table for result categories.
    Values:
    1: Product Defect
    2: Automation Defect
    3: Others
    """
    id = models.AutoField(primary_key=True)
    category_id = models.IntegerField(db_column='category_id', unique=True)
    category_type = models.CharField(db_column='category_type', max_length=100)

    class Meta:
        db_table = 'qm_app_lu_result_category'

    def __str__(self):
        return f"{self.category_id}: {self.category_type}"


class LUResultFailureType(models.Model):
    """
    Lookup table for failure types.
    Values:
    1: Newly Occurred
    2: Recurring
    """
    id = models.AutoField(primary_key=True)
    failure_id = models.IntegerField(db_column='failure_id', unique=True)
    failure_type = models.CharField(db_column='failure_type', max_length=100)

    class Meta:
        db_table = 'qm_app_lu_result_failure_type'

    def __str__(self):
        return f"{self.failure_id}: {self.failure_type}"


class ABATestResult(models.Model):
    test_id = models.IntegerField(db_column='test_id', null=True, blank=True)
    test_result_id = models.BigIntegerField(
        db_column='test_result_id', primary_key=True)
    test_group_id = models.IntegerField(
        db_column='test_group_id', null=True, blank=True)
    team_id = models.IntegerField(db_column='team_id', null=True, blank=True)
    team_name = models.CharField(
        db_column='team_name', max_length=48, null=True, blank=True)
    fullname = models.CharField(
        db_column='fullname', max_length=50, null=True, blank=True)
    email = models.CharField(
        db_column='email', max_length=50, null=True, blank=True)
    transversal = models.CharField(
        db_column='transversal', max_length=30, null=True, blank=True)
    scrum_master = models.CharField(
        db_column='scrum_master', max_length=30, null=True, blank=True)
    timezone = models.CharField(
        db_column='timezone', max_length=30, null=True, blank=True)
    test_name = models.CharField(
        db_column='test_name', max_length=60, null=True, blank=True)
    branch = models.CharField(db_column='branch', max_length=50)
    branch_id = models.IntegerField(db_column='branch_id')
    is_active = models.SmallIntegerField(db_column='is_active')
    build_number = models.CharField(db_column='build_number', max_length=255)
    level_id = models.IntegerField(db_column='level_id', null=True, blank=True)
    level_name = models.CharField(
        db_column='level_name', max_length=50, null=True, blank=True)
    consolidate_status = models.IntegerField(
        db_column='consolidate_status', null=True, blank=True)
    consolidate_status_nm = models.CharField(
        db_column='consolidate_status_nm', max_length=16, null=True, blank=True)
    os = models.CharField(db_column='os', max_length=50)
    url = models.CharField(
        db_column='url', max_length=50, null=True, blank=True)
    result_link = models.CharField(
        db_column='result_link', max_length=383, null=True, blank=True)
    start_time = models.DateTimeField(
        db_column='start_time', null=True, blank=True)
    end_time = models.DateTimeField(
        db_column='end_time', null=True, blank=True)
    duration = models.DecimalField(
        db_column='duration', max_digits=29, decimal_places=13, null=True, blank=True)
    result_type_id = models.IntegerField(
        db_column='result_type_id', null=True, blank=True)
    result_type = models.CharField(
        db_column='result_type', max_length=50, null=True, blank=True)
    concatenated_notes = models.CharField(
        db_column='concatenated_notes', max_length=8000, null=True, blank=True)
    is_gas_crash_reported = models.SmallIntegerField(
        db_column='is_gas_crash_reported')
    is_gts_issue_reported = models.SmallIntegerField(
        db_column='is_gts_issue_reported')
    is_leak = models.IntegerField(db_column='is_leak', null=True, blank=True)
    is_assertion_reported = models.SmallIntegerField(
        db_column='is_assertion_reported', null=True, blank=True)
    scenario_groupname = models.CharField(
        db_column='scenario_groupname', max_length=255, null=True, blank=True)
    result_location = models.CharField(
        db_column='result_location', max_length=100, null=True, blank=True)
    tot_nbr_passed = models.IntegerField(
        db_column='tot_nbr_passed', null=True, blank=True)
    tot_nbr_failed = models.IntegerField(
        db_column='tot_nbr_failed', null=True, blank=True)
    tot_nbr_mismatched = models.IntegerField(
        db_column='tot_nbr_mismatched', null=True, blank=True)
    tot_nbr = models.IntegerField(db_column='tot_nbr', null=True, blank=True)
    rally_test_set_object_id = models.CharField(
        db_column='rally_test_set_object_id', max_length=20, null=True, blank=True)
    note_mod_time = models.DateTimeField(
        db_column='note_mod_time', null=True, blank=True)
    os_id = models.IntegerField(db_column='os_id', null=True, blank=True)
    rally_tc_id = models.CharField(
        db_column='rally_tc_id', max_length=10, null=True, blank=True)
    rally_tc_id_reg = models.CharField(
        db_column='rally_tc_id_reg', max_length=15, null=True, blank=True)
    note = models.CharField(
        db_column='note', max_length=60, null=True, blank=True)
    update_status_id = models.IntegerField(db_column='update_status_id')
    update_status = models.CharField(db_column='update_status', max_length=15)
    defect_nbr = models.CharField(
        db_column='defect_nbr', max_length=8000, null=True, blank=True)
    usr_stry_nbr = models.CharField(
        db_column='usr_stry_nbr', max_length=8000, null=True, blank=True)
    test_history_link = models.CharField(
        db_column='test_history_link', max_length=8000, null=True, blank=True)
    data_refresh_ts = models.DateTimeField(db_column='data_refresh_ts')
    rally_tc_coal = models.CharField(
        db_column='rally_tc_coal', max_length=15, null=True, blank=True)
    # Add new fields
    note_title = models.CharField(
        db_column='note_title', max_length=255, null=True, blank=True)
    note_description = models.TextField(
        db_column='note_description', null=True, blank=True)
    log_data = models.TextField(
        db_column='log_data', null=True, blank=True)
    save_to_chroma = models.IntegerField(db_column='save_to_chroma', default=0)
    save_to_log = models.IntegerField(db_column='save_to_log', default=0)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'start_time') and self.start_time:
            self.start_time = make_aware_if_naive(self.start_time)
        if hasattr(self, 'end_time') and self.end_time:
            self.end_time = make_aware_if_naive(self.end_time)
        if hasattr(self, 'note_mod_time') and self.note_mod_time:
            self.note_mod_time = make_aware_if_naive(self.note_mod_time)
        if hasattr(self, 'data_refresh_ts') and self.data_refresh_ts:
            self.data_refresh_ts = make_aware_if_naive(self.data_refresh_ts)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_testresult'
        indexes = [
            models.Index(fields=['build_number'], name='idx_tr_build_number'),
            models.Index(fields=['level_id'], name='idx_tr_level_id'),
            models.Index(fields=['consolidate_status'], name='idx_tr_consolidate_status'),
            models.Index(fields=['test_name'], name='idx_tr_test_name'),
            models.Index(fields=['result_type'], name='idx_tr_result_type'),
            models.Index(fields=['test_result_id'], name='idx_tr_test_result_id'),
            models.Index(fields=['build_number', 'level_id', 'consolidate_status'], name='idx_tr_compound'),
            models.Index(fields=['test_name', 'build_number'], name='idx_tr_test_build'),
        ]


class ABABuildResult(models.Model):
    """
    This model represents the TABA_EXE_BUILD table in the source SQL Server database.
    """
    id = models.AutoField(primary_key=True)
    branch = models.CharField(
        db_column='branch', max_length=50, null=False, blank=False)
    branch_id = models.IntegerField(
        db_column='branch_id')
    rally_production_release = models.CharField(
        db_column='rally_production_release', max_length=100, null=True, blank=True)
    is_active = models.SmallIntegerField(
        db_column='is_active', null=False, blank=False)
    release_type = models.CharField(
        db_column='release_type', max_length=2, null=True, blank=True)
    build_number = models.CharField(
        db_column='build_number', max_length=255, null=False, blank=False)
    i = models.CharField(
        db_column='i', max_length=255, null=False, blank=False)
    c = models.CharField(
        db_column='c', max_length=255, null=False, blank=False)
    level_id = models.IntegerField(
        db_column='level_id', null=True, blank=True)
    level_name = models.CharField(
        db_column='level_name', max_length=50, null=True, blank=True)
    is_synced = models.BooleanField(
        db_column='is_synced', null=False, blank=False)
    depends_on = models.IntegerField(
        db_column='depends_on', null=True, blank=True)
    is_executive_level = models.BooleanField(
        db_column='is_executive_level', null=False, blank=False)
    consolidate_status = models.IntegerField(
        db_column='consolidate_status', null=True, blank=True)
    consolidate_status_nm = models.CharField(
        db_column='consolidate_status_nm', max_length=16, null=False, blank=False)
    test_group_id = models.IntegerField(
        db_column='test_group_id', null=True, blank=True)
    deadline = models.DateTimeField(
        db_column='deadline', null=True, blank=True)
    os = models.CharField(
        db_column='os', max_length=50, null=False, blank=False)
    url = models.CharField(
        db_column='url', max_length=50, null=True, blank=True)
    execution_os_id = models.IntegerField(
        db_column='execution_os_id', null=True, blank=True)
    rally_os_name = models.CharField(
        db_column='rally_os_name', max_length=48, null=True, blank=True)
    planned_tests = models.IntegerField(
        db_column='planned_tests', null=True, blank=True)
    completed_tests = models.IntegerField(
        db_column='completed_tests', null=True, blank=True)
    tot_nbr_passed = models.IntegerField(
        db_column='tot_nbr_passed', null=True, blank=True)
    tot_nbr_failed = models.IntegerField(
        db_column='tot_nbr_failed', null=True, blank=True)
    tot_nbr_mismatched = models.IntegerField(
        db_column='tot_nbr_mismatched', null=True, blank=True)
    tot_nbr = models.IntegerField(
        db_column='tot_nbr', null=True, blank=True)
    build_consolidation_link = models.CharField(
        db_column='build_consolidation_link', max_length=958, null=True, blank=True)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'deadline') and self.deadline:
            self.deadline = make_aware_if_naive(self.deadline)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_buildresult'


class ABATestAnalysis(models.Model):
    """
    This model represents test analysis data for ABA tests.
    """
    id = models.AutoField(primary_key=True, db_column='id')
    test_id = models.IntegerField(db_column='test_id', null=True, blank=True)
    test_name = models.CharField(db_column='test_name', max_length=255, null=True, blank=True)
    test_result_id = models.BigIntegerField(db_column='test_result_id', null=True, blank=True)
    note_id = models.CharField(db_column='note_id', max_length=100, null=True, blank=True)
    note_title = models.CharField(db_column='note_title', max_length=255, null=True, blank=True)
    note_description = models.TextField(db_column='note_description', null=True, blank=True)
    note_result_id = models.BigIntegerField(db_column='note_result_id', null=True, blank=True)
    note_build_number = models.CharField(db_column='note_build_number', max_length=100, null=True, blank=True)
    note_source = models.CharField(db_column='note_source', max_length=100, null=True, blank=True)
    build_number = models.CharField(db_column='build_number', max_length=255, null=True, blank=True)
    last_failed_build_number = models.CharField(db_column='last_failed_build_number', max_length=255, null=True, blank=True)
    last_failed_result_id = models.BigIntegerField(db_column='last_failed_result_id', null=True, blank=True)
    failure_category = models.IntegerField(db_column='failure_category', null=True, blank=True)
    failure_type = models.IntegerField(db_column='failure_type', null=True, blank=True)
    reason = models.TextField(db_column='reason', null=True, blank=True)
    level_id = models.IntegerField(db_column='level_id', null=True, blank=True)
    chroma_entries = models.TextField(db_column='chroma_entries', null=True, blank=True)
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)
    consolidate_status = models.IntegerField(db_column='consolidate_status', default=0)
    action = models.CharField(db_column='action', max_length=255, null=True, blank=True)
    type = models.CharField(db_column='type', max_length=100, null=True, blank=True)
    scenario_groupname = models.CharField(db_column='scenario_groupname', max_length=255, null=True, blank=True)
    scenario = models.JSONField(db_column='scenario', null=True, blank=True)
    chroma_log = models.TextField(db_column='chroma_log', null=True, blank=True)
    distance = models.FloatField(db_column='distance', null=True, blank=True)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'create_time_stamp') and self.create_time_stamp:
            self.create_time_stamp = make_aware_if_naive(self.create_time_stamp)
        if hasattr(self, 'update_time_stamp') and self.update_time_stamp:
            self.update_time_stamp = make_aware_if_naive(self.update_time_stamp)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_testanalysis'
        indexes = [
            models.Index(fields=['build_number'], name='idx_ana_build_number'),
            models.Index(fields=['level_id'], name='idx_ana_level_id'),
            models.Index(fields=['consolidate_status'], name='idx_ana_consolidate_status'),
            models.Index(fields=['test_name'], name='idx_ana_test_name'),
            models.Index(fields=['note_id'], name='idx_ana_note_id'),
            models.Index(fields=['build_number', 'level_id', 'consolidate_status'], name='idx_ana_compound'),
        ]


class ABATestAnalysisSummary(models.Model):
    """
    This model represents summary data for ABA test analysis.
    """
    id = models.AutoField(primary_key=True, db_column='id')
    build_number = models.CharField(db_column='build_number', max_length=100, null=True, blank=True)
    planned_tests = models.IntegerField(db_column='planned_tests', null=True, blank=True)
    completed_tests = models.IntegerField(db_column='completed_tests', null=True, blank=True)
    passed_ratio = models.FloatField(db_column='passed_ratio', null=True, blank=True)
    failed_ratio = models.FloatField(db_column='failed_ratio', null=True, blank=True)
    mismatched_ratio = models.FloatField(db_column='mismatched_ratio', null=True, blank=True)
    newly_occurred_failures_num = models.IntegerField(db_column='newly_occurred_failures_num', null=True, blank=True)
    old_failures_num = models.IntegerField(db_column='old_failures_num', null=True, blank=True)
    old_similiar_failures_num = models.IntegerField(db_column='old_similiar_failures_num', null=True, blank=True)
    history_recurring_failures_num = models.IntegerField(db_column='history_recurring_failures_num', null=True, blank=True)
    failure_type = models.IntegerField(db_column='failure_type', null=True, blank=True)
    total_failures = models.IntegerField(db_column='total_failures', null=True, blank=True)
    product_defect_num = models.IntegerField(db_column='product_defect_num', null=True, blank=True)
    automation_defect_num = models.IntegerField(db_column='automation_defect_num', null=True, blank=True)
    others_num = models.IntegerField(db_column='others_num', null=True, blank=True)
    need_manual_check_num = models.IntegerField(db_column='need_manual_check_num', null=True, blank=True)
    high_confidence_num = models.IntegerField(db_column='high_confidence_num', null=True, blank=True)
    medium_confidence_num = models.IntegerField(db_column='medium_confidence_num', null=True, blank=True)
    low_confidence_num = models.IntegerField(db_column='low_confidence_num', null=True, blank=True)
    key_insights = models.TextField(db_column='key_insights', null=True, blank=True)
    recommended_actions = models.TextField(db_column='recommended_actions', null=True, blank=True)
    os_distribution = models.CharField(db_column='os_distribution', max_length=100, null=True, blank=True)
    level_id = models.IntegerField(db_column='level_id', null=True, blank=True)
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)
    consolidate_status = models.IntegerField(db_column='consolidate_status', default=0)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'create_time_stamp') and self.create_time_stamp:
            self.create_time_stamp = make_aware_if_naive(self.create_time_stamp)
        if hasattr(self, 'update_time_stamp') and self.update_time_stamp:
            self.update_time_stamp = make_aware_if_naive(self.update_time_stamp)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_testanalysis_summary'
        indexes = [
            models.Index(fields=['build_number'], name='idx_sum_build_number'),
            models.Index(fields=['level_id'], name='idx_sum_level_id'),
            models.Index(fields=['consolidate_status'], name='idx_sum_consolidate_status'),
            models.Index(fields=['build_number', 'level_id', 'consolidate_status'], name='idx_sum_compound'),
        ]


class ABALUAnalysis(models.Model):
    """This table stores the analysis result for each test result"""
    id = models.AutoField(primary_key=True, db_column='id')
    test_id = models.BigIntegerField(db_column='test_id', null=True, blank=True)  # Nullable - notes can exist independently
    note_id = models.CharField(db_column='note_id', max_length=100, null=False, unique=True)
    note_title = models.CharField(db_column='note_title', max_length=255, null=True, blank=True)
    note_description = models.TextField(db_column='note_description', null=True, blank=True)
    log_data = models.TextField(db_column='log_data', null=True, blank=True)
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)
    category_id = models.IntegerField(db_column='category_id', null=True, blank=True)
    reason = models.TextField(db_column='reason', null=True, blank=True)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'create_time_stamp') and self.create_time_stamp:
            self.create_time_stamp = make_aware_if_naive(self.create_time_stamp)
        if hasattr(self, 'update_time_stamp') and self.update_time_stamp:
            self.update_time_stamp = make_aware_if_naive(self.update_time_stamp)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_lu_analysis'
        indexes = [
            models.Index(fields=['note_id'], name='idx_lu_note_id'),
            models.Index(fields=['category_id'], name='idx_lu_category_id'),
            models.Index(fields=['test_id'], name='idx_lu_test_id'),
        ]


class ABALULog(models.Model):
    """This table stores the log data for each test result link"""
    id = models.AutoField(primary_key=True, db_column='id')
    test_result_link = models.CharField(db_column='test_result_link', max_length=255, null=False, unique=True)
    log_data = models.JSONField(db_column='log_data', null=True, blank=True)
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)

    def save(self, *args, **kwargs):
        # Make all datetime fields timezone-aware before saving
        if hasattr(self, 'create_time_stamp') and self.create_time_stamp:
            self.create_time_stamp = make_aware_if_naive(self.create_time_stamp)
        if hasattr(self, 'update_time_stamp') and self.update_time_stamp:
            self.update_time_stamp = make_aware_if_naive(self.update_time_stamp)

        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_lu_log'
