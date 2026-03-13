# Removed unused import: from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
# Removed unused import: from django.contrib.auth import update_session_auth_hash
# Removed unused import: from django.contrib.auth.forms import PasswordResetForm
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from asgiref.sync import sync_to_async
import json

from ..models.user_models import UserProfile, UserRole, LoginAttempt
from ..utils.logger import LoggerManager
user_logger = LoggerManager.get_logger("user_service")


def require_admin_role(view_func):
    """Decorator to ensure user has admin role"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')

        try:
            profile = request.user.profile
            if not profile.can_manage_users():
                messages.error(request, 'Access denied. Admin role required.')
                return redirect('dashboard')
        except UserProfile.DoesNotExist:
            messages.error(request, 'User profile not found.')
            return redirect('dashboard')

        return view_func(request, *args, **kwargs)
    return wrapper


@login_required
@require_admin_role
async def user_management(request):
    """User management page - list and manage users"""
    search_query = request.GET.get('search', '')
    role_filter = request.GET.get('role', '')
    page_number = request.GET.get('page', 1)

    # Build query
    users_query = User.objects.select_related('profile').all()

    if search_query:
        users_query = users_query.filter(
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query)
        )

    if role_filter:
        users_query = users_query.filter(profile__role=role_filter)

    # Get users data
    users_data = await sync_to_async(list)(
        users_query.order_by('username')
    )

    # Paginate results
    paginator = Paginator(users_data, 20)  # Show 20 users per page
    page_obj = paginator.get_page(page_number)

    # Get total stats
    total_users = await sync_to_async(User.objects.count)()
    total_admins = await sync_to_async(
        lambda: UserProfile.objects.filter(role=UserRole.ADMIN).count()
    )()
    total_guests = await sync_to_async(
        lambda: UserProfile.objects.filter(role=UserRole.GUEST).count()
    )()

    context = {
        'current_section': 'settings',
        'page_obj': page_obj,
        'search_query': search_query,
        'role_filter': role_filter,
        'user_roles': UserRole.choices,
        'total_users': total_users,
        'total_admins': total_admins,
        'total_guests': total_guests,
    }

    from django.template.loader import get_template
    from django.http import HttpResponse

    # Use proper async rendering to avoid StreamingHttpResponse warnings
    template = get_template('qm_app/user_management.html')
    content = await sync_to_async(template.render, thread_sensitive=True)(context, request)
    return HttpResponse(content)


@login_required
@require_admin_role
@require_POST
async def update_user_role(request):
    """Update user role"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')
        new_role = data.get('role')

        if new_role not in [choice[0] for choice in UserRole.choices]:
            return JsonResponse({'success': False, 'message': 'Invalid role'})

        user = await sync_to_async(get_object_or_404)(User, id=user_id)

        # Prevent admin from changing their own role
        if user.id == request.user.id:
            return JsonResponse({
                'success': False,
                'message': 'You cannot change your own role'
            })

        # Get or create profile
        try:
            profile = await sync_to_async(lambda: user.profile)()
        except UserProfile.DoesNotExist:
            profile = await sync_to_async(UserProfile.objects.create)(
                user=user,
                role=new_role
            )
        else:
            profile.role = new_role
            await sync_to_async(profile.save)()

        jenkins_logger.info(f"User {user.username} role updated to {new_role} by {request.user.username}")

        return JsonResponse({
            'success': True,
            'message': f'User role updated to {profile.get_role_display()}'
        })

    except Exception as e:
        jenkins_logger.error(f"Error updating user role: {str(e)}")
        return JsonResponse({'success': False, 'message': 'Failed to update user role'})


@login_required
@require_admin_role
@require_POST
async def reset_user_password(request):
    """Reset user password"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')
        new_password = data.get('new_password')

        if len(new_password) < 8:
            return JsonResponse({
                'success': False,
                'message': 'Password must be at least 8 characters long'
            })

        user = await sync_to_async(get_object_or_404)(User, id=user_id)

        # Set new password
        user.set_password(new_password)
        await sync_to_async(user.save)()

        jenkins_logger.info(f"Password reset for user {user.username} by {request.user.username}")

        return JsonResponse({
            'success': True,
            'message': f'Password reset successfully for {user.username}'
        })

    except Exception as e:
        jenkins_logger.error(f"Error resetting password: {str(e)}")
        return JsonResponse({'success': False, 'message': 'Failed to reset password'})


@login_required
@require_admin_role
@require_POST
async def toggle_user_status(request):
    """Toggle user active status"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')

        user = await sync_to_async(get_object_or_404)(User, id=user_id)

        # Prevent admin from deactivating themselves
        if user.id == request.user.id:
            return JsonResponse({
                'success': False,
                'message': 'You cannot deactivate your own account'
            })

        user.is_active = not user.is_active
        await sync_to_async(user.save)()

        status = "activated" if user.is_active else "deactivated"
        jenkins_logger.info(f"User {user.username} {status} by {request.user.username}")

        return JsonResponse({
            'success': True,
            'message': f'User {user.username} {status} successfully',
            'is_active': user.is_active
        })

    except Exception as e:
        jenkins_logger.error(f"Error toggling user status: {str(e)}")
        return JsonResponse({'success': False, 'message': 'Failed to update user status'})


@login_required
@require_admin_role
async def login_attempts(request):
    """View login attempts"""
    search_query = request.GET.get('search', '')
    success_filter = request.GET.get('success', '')
    page_number = request.GET.get('page', 1)

    # Build query
    attempts_query = LoginAttempt.objects.all()

    if search_query:
        attempts_query = attempts_query.filter(
            Q(username__icontains=search_query) |
            Q(ip_address__icontains=search_query)
        )

    if success_filter:
        attempts_query = attempts_query.filter(success=success_filter == 'true')

    # Get attempts data
    attempts_data = await sync_to_async(list)(
        attempts_query.order_by('-timestamp')
    )

    # Paginate results
    paginator = Paginator(attempts_data, 50)  # Show 50 attempts per page
    page_obj = paginator.get_page(page_number)

    # Get stats
    total_attempts = await sync_to_async(LoginAttempt.objects.count)()
    successful_attempts = await sync_to_async(
        lambda: LoginAttempt.objects.filter(success=True).count()
    )()
    failed_attempts = total_attempts - successful_attempts

    context = {
        'current_section': 'settings',
        'page_obj': page_obj,
        'search_query': search_query,
        'success_filter': success_filter,
        'total_attempts': total_attempts,
        'successful_attempts': successful_attempts,
        'failed_attempts': failed_attempts,
    }

    from django.template.loader import get_template
    from django.http import HttpResponse

    # Use proper async rendering to avoid StreamingHttpResponse warnings
    template = get_template('qm_app/login_attempts.html')
    content = await sync_to_async(template.render, thread_sensitive=True)(context, request)
    return HttpResponse(content)


@login_required
@require_admin_role
@require_POST
async def create_user(request):
    """Create a new user"""
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        first_name = data.get('first_name', '').strip()
        last_name = data.get('last_name', '').strip()
        password = data.get('password', '')
        role = data.get('role', UserRole.GUEST)

        # Validation
        if not username:
            return JsonResponse({'success': False, 'message': 'Username is required'})

        if len(password) < 8:
            return JsonResponse({
                'success': False,
                'message': 'Password must be at least 8 characters long'
            })

        if role not in [choice[0] for choice in UserRole.choices]:
            return JsonResponse({'success': False, 'message': 'Invalid role'})

        # Check if username already exists
        if await sync_to_async(User.objects.filter(username=username).exists)():
            return JsonResponse({'success': False, 'message': 'Username already exists'})

        # Create user
        user = await sync_to_async(User.objects.create_user)(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=password
        )

        # Update profile role (signal will create profile with default role)
        profile = await sync_to_async(lambda: user.profile)()
        profile.role = role
        await sync_to_async(profile.save)()

        jenkins_logger.info(f"New user {username} created by {request.user.username}")

        return JsonResponse({
            'success': True,
            'message': f'User {username} created successfully'
        })

    except Exception as e:
        jenkins_logger.error(f"Error creating user: {str(e)}")
        return JsonResponse({'success': False, 'message': 'Failed to create user'})
