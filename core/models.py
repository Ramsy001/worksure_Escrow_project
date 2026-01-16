"""
Models for WorkSure Escrow Platform

This module defines the core data models:
- Profile: Extends Django User with role (Client/Freelancer)
- Job: Job postings created by clients
- EscrowTransaction: Tracks escrow funding and release
- Submission: Work submissions by freelancers
"""

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


class Profile(models.Model):
    """
    User Profile extending Django User model
    Stores role information (Client or Freelancer)
    """
    ROLE_CHOICES = [
        ('client', 'Client'),
        ('freelancer', 'Freelancer'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    is_approved = models.BooleanField(default=False)  # Admin approval required
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"


class Job(models.Model):
    """
    Job/Project model
    Created by clients, can be accepted by freelancers
    """
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_escrow', 'In Escrow'),
        ('in_progress', 'In Progress'),
        ('pending_approval', 'Pending Approval'),
        ('completed', 'Completed'),
        ('released', 'Released'),
        ('disputed', 'Disputed'),
        ('cancelled', 'Cancelled'),
    ]
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posted_jobs')
    freelancer = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='accepted_jobs'
    )
    budget = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    is_funded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deadline = models.DateField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Job'
        verbose_name_plural = 'Jobs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"


class EscrowTransaction(models.Model):
    """
    Escrow Transaction model
    Tracks funding and release of escrow funds
    """
    TRANSACTION_TYPES = [
        ('funded', 'Funded'),
        ('released', 'Released'),
        ('refunded', 'Refunded'),
    ]
    
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Escrow Transaction'
        verbose_name_plural = 'Escrow Transactions'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.amount} for {self.job.title}"


class Submission(models.Model):
    """
    Work Submission model
    Freelancers submit completed work for client approval
    """
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name='submission')
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submissions')
    description = models.TextField()
    file_upload = models.FileField(upload_to='submissions/', blank=True, null=True)
    # Optional external URL (e.g., live demo, GitHub link)
    external_link = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    client_feedback = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Submission'
        verbose_name_plural = 'Submissions'
        ordering = ['-submitted_at']
    
    def __str__(self):
        return f"Submission for {self.job.title} - {self.get_status_display()}"


class SubmissionScreenshot(models.Model):
    """
    Screenshot model for work submissions
    Allows freelancers to upload multiple screenshots per submission
    """
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name='screenshots')
    image = models.ImageField(upload_to='submissions/screenshots/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Submission Screenshot'
        verbose_name_plural = 'Submission Screenshots'
        ordering = ['uploaded_at']
    
    def __str__(self):
        return f"Screenshot for {self.submission.job.title}"


class Dispute(models.Model):
    """
    Dispute model
    Tracks disputes between clients and freelancers
    """
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]
    
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='disputes')
    raised_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='disputes_raised')
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Dispute'
        verbose_name_plural = 'Disputes'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Dispute for {self.job.title} - {self.get_status_display()}"


class Message(models.Model):
    """
    Message model for direct communication between clients and freelancers
    Linked to a specific job for contextual communication
    """
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
        ordering = ['created_at']
    
    def __str__(self):
        return f"Message from {self.sender.username} to {self.receiver.username} on {self.job.title}"


