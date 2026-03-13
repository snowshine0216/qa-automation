from django.urls import path
from ..views import user_management

urlpatterns = [
    path('users/', user_management.user_management, name='user_management'),
    path('users/create/', user_management.create_user, name='create_user'),
    path('users/update-role/', user_management.update_user_role, name='update_user_role'),
    path('users/reset-password/', user_management.reset_user_password, name='reset_user_password'),
    path('users/toggle-status/', user_management.toggle_user_status, name='toggle_user_status'),
    path('login-attempts/', user_management.login_attempts, name='login_attempts'),
]
