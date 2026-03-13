from django.db import models


class ABAReviewSummary(models.Model):
    """
    This model represents the summary of the ABA review.
    """
    id = models.AutoField(primary_key=True, db_column='id')
    build_number = models.CharField(db_column='build_number', max_length=100, null=True, blank=True)
    level_id = models.IntegerField(db_column='level_id', null=True, blank=True)
    total_cnt = models.IntegerField(db_column='total_cnt', null=True, default=0)  # type: ignore[arg-type]
    no_review_cnt = models.IntegerField(db_column='no_review_cnt', null=True, default=0)  # type: ignore[arg-type]
    tp_cnt = models.IntegerField(db_column='tp_cnt', null=True, default=0)  # type: ignore[arg-type]
    fp_cnt = models.IntegerField(db_column='fp_cnt', null=True, default=0)  # type: ignore[arg-type]
    fn_cnt = models.IntegerField(db_column='fn_cnt', null=True, default=0)  # type: ignore[arg-type]
    tn_cnt = models.IntegerField(db_column='tn_cnt', null=True, default=0)  # type: ignore[arg-type]
    match_tp_cnt = models.IntegerField(db_column='match_tp_cnt', null=True, default=0)  # type: ignore[arg-type]
    match_fp_cnt = models.IntegerField(db_column='match_fp_cnt', null=True, default=0)  # type: ignore[arg-type]
    match_fn_cnt = models.IntegerField(db_column='match_fn_cnt', null=True, default=0)  # type: ignore[arg-type]
    match_tn_cnt = models.IntegerField(db_column='match_tn_cnt', null=True, default=0)  # type: ignore[arg-type]
    similar_tp_cnt = models.IntegerField(db_column='similar_tp_cnt', null=True, default=0)  # type: ignore[arg-type]
    similar_fp_cnt = models.IntegerField(db_column='similar_fp_cnt', null=True, default=0)  # type: ignore[arg-type]
    similar_fn_cnt = models.IntegerField(db_column='similar_fn_cnt', null=True, default=0)  # type: ignore[arg-type]
    similar_tn_cnt = models.IntegerField(db_column='similar_tn_cnt', null=True, default=0)  # type: ignore[arg-type]
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)

    class Meta:
        db_table = 'qm_app_aba_review_summary'
        verbose_name = 'ABA Review Summary'
        verbose_name_plural = 'ABA Review Summaries'
        ordering = ['-build_number']
        indexes = [
            models.Index(fields=['build_number']),
        ]


class ABAReviewDetail(models.Model):
    """
    This model represents the detail of the ABA review.
    """
    id = models.AutoField(primary_key=True, db_column='id')
    build_number = models.CharField(db_column='build_number', max_length=100, null=True, blank=True)
    level_id = models.IntegerField(db_column='level_id', null=True, blank=True)
    test_id = models.IntegerField(db_column='test_id', null=True, blank=True)  # type: ignore[arg-type]
    test_name = models.CharField(db_column='test_name', max_length=100, null=True, blank=True)
    test_result_id = models.BigIntegerField(db_column='test_result_id', null=True, blank=True)
    note_source = models.CharField(db_column='note_source', max_length=100, null=True, blank=True)
    actual_note_id = models.CharField(db_column='actual_note_id', max_length=100, null=True, blank=True)
    actual_category_id = models.IntegerField(db_column='actual_category_id', null=True, blank=True)  # type: ignore[arg-type]
    expected_note_id = models.CharField(db_column='expected_note_id', max_length=100, null=True, blank=True)
    expected_category_id = models.IntegerField(db_column='expected_category_id', null=True, blank=True)  # type: ignore[arg-type]
    reason = models.TextField(db_column='reason', null=True, blank=True)
    create_time_stamp = models.DateTimeField(db_column='create_time_stamp', auto_now_add=True)
    update_time_stamp = models.DateTimeField(db_column='update_time_stamp', auto_now=True)
    failure_type = models.IntegerField(db_column='failure_type', null=True, blank=True)  # type: ignore[arg-type]

    class Meta:
        db_table = 'qm_app_aba_review_detail'
        verbose_name = 'ABA Review Detail'
        verbose_name_plural = 'ABA Review Details'
        ordering = ['-build_number']
        indexes = [
            models.Index(fields=['build_number']),
        ]
