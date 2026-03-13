from django.urls import path
from qm_app.views import code_migration

urlpatterns = [
    path('', code_migration.code_migration_home, name='code_migration_home'),
    path('upload/', code_migration.upload_files, name='upload_files'),
    path('process/', code_migration.process_code_migration, name='process_code_migration'),
    path('configs/', code_migration.get_default_configs, name='get_default_configs'),
    path('files/', code_migration.list_uploaded_files, name='list_uploaded_files'),
]
