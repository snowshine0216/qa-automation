from django.contrib.auth import logout
from django.shortcuts import redirect
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.views import LoginView
from django.urls import reverse_lazy
from asgiref.sync import sync_to_async


@require_http_methods(["GET", "POST"])
def custom_logout_view(request):
    """
    Custom logout view that handles both GET and POST requests
    and redirects to login page
    """
    if request.user.is_authenticated:
        username = request.user.username
        logout(request)
        messages.success(request, f'You have been successfully logged out, {username}.')

    # Redirect to home page
    return redirect('dashboard')


async def async_logout_view(request):
    """
    Async version of logout view
    """
    if request.user.is_authenticated:
        username = request.user.username
        await sync_to_async(logout)(request)
        messages.success(request, f'You have been successfully logged out, {username}.')

    # Redirect to home page
    return redirect('dashboard')


class CustomLoginView(LoginView):
    """
    Custom login view with enhanced functionality
    """
    template_name = 'registration/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        """Redirect to next parameter or dashboard after successful login"""
        next_url = self.request.GET.get('next')
        if next_url:
            return next_url
        return reverse_lazy('dashboard')

    def form_valid(self, form):
        """Add success message on login"""
        response = super().form_valid(form)
        messages.success(self.request, f'Welcome back, {self.request.user.username}!')
        return response

    def form_invalid(self, form):
        """Add error message on failed login"""
        response = super().form_invalid(form)
        messages.error(self.request, 'Invalid username or password. Please try again.')
        return response
