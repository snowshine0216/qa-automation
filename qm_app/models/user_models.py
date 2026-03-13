from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserRole(models.TextChoices):
    """User roles for access control"""
    GUEST = 'guest', 'Guest'
    ADMIN = 'admin', 'Admin'


class UserProfile(models.Model):
    """Extended user profile with role-based access control"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.GUEST,
        help_text="User role determines access permissions"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Additional profile fields
    department = models.CharField(max_length=100, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'qm_user_profiles'
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        """Check if user has admin role"""
        return self.role == UserRole.ADMIN

    @property
    def is_guest(self):
        """Check if user has guest role"""
        return self.role == UserRole.GUEST

    def can_access_aba_analysis(self):
        """Check if user can access ABA Analysis"""
        return self.is_admin

    def can_access_aba_reports(self):
        """Check if user can access ABA Reports"""
        return True  # Both admin and guest can access

    def can_access_code_migration(self):
        """Check if user can access Code Migration"""
        return True  # Both admin and guest can access

    def can_manage_users(self):
        """Check if user can manage other users"""
        return self.is_admin


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    """Create or update user profile when user is created/updated"""
    if created:
        # Set admin role for username 'admin', guest for others
        role = UserRole.ADMIN if instance.username == 'admin' else UserRole.GUEST
        UserProfile.objects.create(user=instance, role=role)
    else:
        # Update existing profile if it exists
        if hasattr(instance, 'profile'):
            instance.profile.save()


class LoginAttempt(models.Model):
    """Track login attempts for security"""
    username = models.CharField(max_length=150)
    ip_address = models.GenericIPAddressField()
    success = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    user_agent = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'qm_login_attempts'
        verbose_name = 'Login Attempt'
        verbose_name_plural = 'Login Attempts'
        ordering = ['-timestamp']

    def __str__(self):
        status = "Success" if self.success else "Failed"
        return f"{self.username} - {status} - {self.timestamp}"
