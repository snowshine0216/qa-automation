from django.apps import AppConfig


class QmAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'qm_app'

    def ready(self):
        # Import models to ensure they're discovered
        import qm_app.models.aba_models
        import qm_app.models.rally_models
        import qm_app.models.jenkins_models
        import qm_app.models.test_result_models
        import qm_app.models.aba_review_models
