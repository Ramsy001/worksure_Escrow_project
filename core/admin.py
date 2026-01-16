"""
Django Admin customization for WorkSure
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.utils.html import format_html
from .models import Profile, Job, EscrowTransaction, Submission, Dispute, Message


# Inline admin for Profile
class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'Profile'
    fields = ('role', 'phone', 'address', 'is_approved')


# Extend User Admin
class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'get_role', 'get_approval_status', 'is_staff', 'is_active')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'profile__role', 'profile__is_approved')
    actions = ['approve_users', 'reject_users']
    
    def get_role(self, obj):
        if hasattr(obj, 'profile'):
            return obj.profile.get_role_display()
        return 'No Profile'
    get_role.short_description = 'Role'
    
    def get_approval_status(self, obj):
        if hasattr(obj, 'profile'):
            if obj.profile.is_approved:
                return '✅ Approved'
            else:
                return '⏳ Pending'
        return '❌ No Profile'
    get_approval_status.short_description = 'Approval Status'
    get_approval_status.admin_order_field = 'profile__is_approved'
    
    def approve_users(self, request, queryset):
        """Bulk approve users"""
        count = 0
        for user in queryset:
            if hasattr(user, 'profile'):
                if not user.profile.is_approved:
                    user.profile.is_approved = True
                    user.profile.save()
                    count += 1
        self.message_user(request, f'{count} user(s) approved successfully.')
    approve_users.short_description = 'Approve selected users'
    
    def reject_users(self, request, queryset):
        """Bulk reject/unapprove users"""
        count = 0
        for user in queryset:
            if hasattr(user, 'profile'):
                if user.profile.is_approved:
                    user.profile.is_approved = False
                    user.profile.save()
                    count += 1
        self.message_user(request, f'{count} user(s) rejected/unapproved.')
    reject_users.short_description = 'Reject/unapprove selected users'


# Unregister default User admin and register custom one
admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    """
    Dedicated Profile admin for easy user approval management
    """
    list_display = ('user', 'get_role_badge', 'is_approved', 'get_approval_badge', 'created_at')
    list_filter = ('role', 'is_approved', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone', 'address')
    list_editable = ('is_approved',)  # Allow quick approval toggle
    actions = ['approve_profiles', 'reject_profiles']
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 25
    
    def get_role_badge(self, obj):
        colors = {'client': 'info', 'freelancer': 'success'}
        color = colors.get(obj.role, 'secondary')
        return format_html('<span class="badge badge-{}">{}</span>', color, obj.get_role_display())
    get_role_badge.short_description = 'Role'
    
    def get_approval_badge(self, obj):
        if obj.is_approved:
            return format_html('<span class="badge badge-success">✓ Approved</span>')
        return format_html('<span class="badge badge-warning">⏳ Pending</span>')
    get_approval_badge.short_description = 'Approval'
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'role')
        }),
        ('Approval', {
            'fields': ('is_approved',)
        }),
        ('Contact Information', {
            'fields': ('phone', 'address'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def approve_profiles(self, request, queryset):
        """Bulk approve profiles"""
        updated = queryset.update(is_approved=True)
        self.message_user(request, f'{updated} profile(s) approved successfully.')
    approve_profiles.short_description = 'Approve selected profiles'
    
    def reject_profiles(self, request, queryset):
        """Bulk reject/unapprove profiles"""
        updated = queryset.update(is_approved=False)
        self.message_user(request, f'{updated} profile(s) rejected/unapproved.')
    reject_profiles.short_description = 'Reject/unapprove selected profiles'


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    """
    Admin interface for Job model
    """
    list_display = ('title', 'client', 'freelancer', 'budget', 'get_status_badge', 'get_funded_badge', 'created_at')
    list_filter = ('status', 'is_funded', 'created_at')
    search_fields = ('title', 'description', 'client__username', 'freelancer__username')
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 25
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Job Information', {
            'fields': ('title', 'description', 'client', 'freelancer', 'budget', 'deadline')
        }),
        ('Status', {
            'fields': ('status', 'is_funded')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_status_badge(self, obj):
        colors = {
            'open': 'success',
            'in_escrow': 'warning',
            'in_progress': 'info',
            'pending_approval': 'info',
            'completed': 'success',
            'released': 'success',
            'disputed': 'danger',
            'cancelled': 'secondary',
        }
        color = colors.get(obj.status, 'secondary')
        return format_html('<span class="badge badge-{}">{}</span>', color, obj.get_status_display())
    get_status_badge.short_description = 'Status'
    
    def get_funded_badge(self, obj):
        if obj.is_funded:
            return format_html('<span class="badge badge-success">✓ Funded</span>')
        return format_html('<span class="badge badge-warning">Not Funded</span>')
    get_funded_badge.short_description = 'Funding'


@admin.register(EscrowTransaction)
class EscrowTransactionAdmin(admin.ModelAdmin):
    """
    Admin interface for EscrowTransaction model
    """
    list_display = ('job', 'get_transaction_type_badge', 'get_amount_formatted', 'created_by', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('job__title', 'created_by__username', 'notes')
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'
    list_per_page = 25
    
    def get_transaction_type_badge(self, obj):
        colors = {
            'funded': 'info',
            'released': 'success',
            'refunded': 'warning',
        }
        color = colors.get(obj.transaction_type, 'secondary')
        return format_html('<span class="badge badge-{}">{}</span>', color, obj.get_transaction_type_display())
    get_transaction_type_badge.short_description = 'Type'
    
    def get_amount_formatted(self, obj):
        return f'KSh {obj.amount:,.2f}'
    get_amount_formatted.short_description = 'Amount'
    get_amount_formatted.admin_order_field = 'amount'


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    """
    Admin interface for Submission model
    """
    list_display = ('job', 'freelancer', 'get_status_badge', 'submitted_at', 'reviewed_at')
    list_filter = ('status', 'submitted_at')
    search_fields = ('job__title', 'freelancer__username', 'description')
    readonly_fields = ('submitted_at',)
    list_per_page = 25
    
    def get_status_badge(self, obj):
        colors = {
            'pending': 'warning',
            'approved': 'success',
            'rejected': 'danger',
        }
        color = colors.get(obj.status, 'secondary')
        return format_html('<span class="badge badge-{}">{}</span>', color, obj.get_status_display())
    get_status_badge.short_description = 'Status'
    fieldsets = (
        ('Submission Details', {
            'fields': ('job', 'freelancer', 'description', 'file_upload')
        }),
        ('Review', {
            'fields': ('status', 'client_feedback', 'reviewed_at')
        }),
        ('Timestamps', {
            'fields': ('submitted_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    """
    Admin interface for Dispute model
    """
    list_display = ('job', 'raised_by', 'get_status_badge', 'created_at', 'resolved_at')
    list_filter = ('status', 'created_at')
    search_fields = ('job__title', 'raised_by__username', 'reason')
    readonly_fields = ('created_at',)
    list_per_page = 25
    date_hierarchy = 'created_at'
    
    def get_status_badge(self, obj):
        colors = {
            'open': 'danger',
            'resolved': 'success',
            'closed': 'secondary',
        }
        color = colors.get(obj.status, 'secondary')
        return format_html('<span class="badge badge-{}">{}</span>', color, obj.get_status_display())
    get_status_badge.short_description = 'Status'
    fieldsets = (
        ('Dispute Information', {
            'fields': ('job', 'raised_by', 'reason')
        }),
        ('Resolution', {
            'fields': ('status', 'admin_notes', 'resolved_at')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        """Auto-set resolved_at when status changes to resolved"""
        if obj.status == 'resolved' and not obj.resolved_at:
            from django.utils import timezone
            obj.resolved_at = timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """
    Admin for managing messages between users
    """
    list_display = ('get_conversation', 'sender', 'receiver', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at', 'job')
    search_fields = ('sender__username', 'receiver__username', 'job__title', 'content')
    readonly_fields = ('sender', 'receiver', 'job', 'created_at', 'content')
    list_per_page = 50
    
    def get_conversation(self, obj):
        return f"{obj.sender.username} → {obj.receiver.username} ({obj.job.title})"
    get_conversation.short_description = 'Conversation'
    
    def has_add_permission(self, request):
        # Prevent direct admin creation of messages
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Only staff can delete messages
        return request.user.is_staff


