"""
URL configuration for core app
"""

from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Home and Authentication
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='core/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # Dashboards
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/client/', views.client_dashboard, name='client_dashboard'),
    path('dashboard/freelancer/', views.freelancer_dashboard, name='freelancer_dashboard'),
    
    # Jobs
    path('jobs/', views.job_list, name='job_list'),
    path('jobs/create/', views.job_create, name='job_create'),
    path('jobs/<int:pk>/', views.job_detail, name='job_detail'),
    path('jobs/<int:pk>/accept/', views.job_accept, name='job_accept'),
    path('jobs/<int:pk>/fund/', views.job_fund, name='job_fund'),
    path('jobs/<int:pk>/delete/', views.job_delete, name='job_delete'),
    path('jobs/<int:pk>/start/', views.job_start, name='job_start'),
    
    # Submissions
    path('jobs/<int:pk>/submit/', views.submission_create, name='submission_create'),
    path('jobs/<int:pk>/approve/', views.submission_approve, name='submission_approve'),
    path('jobs/<int:pk>/reject/', views.submission_reject, name='submission_reject'),
    
    # Disputes
    path('jobs/<int:pk>/dispute/', views.dispute_create, name='dispute_create'),
    
    # Chat
    path('chat/', views.chat_list, name='chat_list'),
    path('jobs/<int:pk>/chat/', views.job_chat, name='job_chat'),
    
    # Chatbot endpoint
    path('chatbot/', views.chatbot, name='chatbot'),
    # MPesa callback endpoint
    path('mpesa/callback/', views.mpesa_callback, name='mpesa_callback'),
    # Admin file browser for MPesa callbacks (staff only)
    path('admin/mpesa-callbacks/', views.mpesa_callbacks_admin, name='mpesa_callbacks_admin'),
]


