from qm_app.models.user_models import UserProfile, UserRole


def user_profile_context(request):
    """
    Context processor to safely add user profile information to templates
    """
    context = {
        'user_has_profile': False,
        'user_is_admin': False,
        'user_is_guest': False,
        'user_can_access_aba_analysis': False,
        'user_can_manage_users': False,
    }

    if request.user.is_authenticated:
        try:
            profile = request.user.profile
            context.update({
                'user_has_profile': True,
                'user_is_admin': profile.is_admin,
                'user_is_guest': profile.is_guest,
                'user_can_access_aba_analysis': profile.can_access_aba_analysis(),
                'user_can_manage_users': profile.can_manage_users(),
                'user_profile': profile,
            })
        except UserProfile.DoesNotExist:
            # Create profile for authenticated user without one
            role = UserRole.ADMIN if request.user.username == 'admin' else UserRole.GUEST
            profile = UserProfile.objects.create(user=request.user, role=role)
            context.update({
                'user_has_profile': True,
                'user_is_admin': profile.is_admin,
                'user_is_guest': profile.is_guest,
                'user_can_access_aba_analysis': profile.can_access_aba_analysis(),
                'user_can_manage_users': profile.can_manage_users(),
                'user_profile': profile,
            })

    return context
