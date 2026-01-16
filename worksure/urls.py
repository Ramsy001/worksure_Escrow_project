"""
URL configuration for worksure project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Count, Q
from core.models import Profile, Job, Dispute
from django.contrib.auth.models import User
from core import views as core_views


@staff_member_required
def custom_admin_index(request):
    """
    Custom admin index page with statistics
    """
    # User Statistics
    total_users = User.objects.count()
    approved_users = Profile.objects.filter(is_approved=True).count()
    pending_users = Profile.objects.filter(is_approved=False).count()
    
    # Job Statistics
    total_jobs = Job.objects.count()
    active_jobs = Job.objects.filter(
        status__in=['open', 'in_escrow', 'in_progress', 'pending_approval']
    ).count()
    
    # Dispute Statistics
    disputes = Dispute.objects.filter(status='open').count()
    
    context = {
        'total_users': total_users,
        'approved_users': approved_users,
        'pending_users': pending_users,
        'total_jobs': total_jobs,
        'active_jobs': active_jobs,
        'disputes': disputes,
    }
    
    # Use the default admin index template but with custom context
    return render(request, 'admin/index.html', {
        **admin.site.each_context(request),
        **context,
        'title': 'Dashboard',
        'app_list': admin.site.get_app_list(request),
    })


# Override admin index
admin.site.index = custom_admin_index


# Custom admin view for approving pending users
from django.shortcuts import render, redirect
from django.contrib import messages
from core.models import Profile


@staff_member_required
def approve_pending_users_view(request):
    """
    Custom admin view to quickly approve pending users
    """
    pending_profiles = Profile.objects.filter(is_approved=False).select_related('user')
    
    if request.method == 'POST':
        profile_ids = request.POST.getlist('profile_ids')
        if profile_ids:
            updated = Profile.objects.filter(id__in=profile_ids).update(is_approved=True)
            messages.success(request, f'{updated} user(s) approved successfully!')
            return redirect('/admin/approve-pending-users/')
    
    context = {
        'pending_profiles': pending_profiles,
        'title': 'Approve Pending Users',
        'opts': Profile._meta,
        'has_view_permission': True,
        'has_add_permission': False,
        'has_change_permission': True,
        'has_delete_permission': False,
    }
    context.update(admin.site.each_context(request))
    return render(request, 'admin/approve_pending_users.html', context)


urlpatterns = [
    path('admin/approve-pending-users/', approve_pending_users_view, name='approve_pending_users'),
    # Custom admin route for browsing MPesa callback files. Put this before admin.site.urls
    path('admin/mpesa-callbacks/', staff_member_required(core_views.mpesa_callbacks_admin), name='mpesa_callbacks_admin'),
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

