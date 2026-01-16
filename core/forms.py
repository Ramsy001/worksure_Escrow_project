"""
Forms for WorkSure Escrow Platform
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Job, Submission, Dispute, Message


class MultipleFileInput(forms.FileInput):
    """Custom widget to allow multiple file uploads."""
    def render(self, name, value, attrs=None, renderer=None):
        attrs = attrs or {}
        attrs['multiple'] = 'multiple'
        return super().render(name, value, attrs, renderer)


class UserRegistrationForm(UserCreationForm):
    """
    User registration form with role selection
    """
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=False)
    last_name = forms.CharField(max_length=30, required=False)
    role = forms.ChoiceField(
        choices=[('client', 'Client'), ('freelancer', 'Freelancer')],
        widget=forms.RadioSelect,
        required=True,
        help_text='Select your role on the platform'
    )
    
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2', 'role')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].help_text = 'Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.'
        self.fields['password1'].help_text = 'Your password must contain at least 8 characters.'
        self.fields['password2'].help_text = 'Enter the same password as before, for verification.'


class JobForm(forms.ModelForm):
    """
    Form for creating/editing jobs
    """
    class Meta:
        model = Job
        fields = ['title', 'description', 'budget', 'deadline']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter job title'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Describe the job requirements...'}),
            'budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
            'deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }
        labels = {
            'title': 'Job Title',
            'description': 'Job Description',
            'budget': 'Budget (USD)',
            'deadline': 'Deadline (Optional)',
        }


class SubmissionForm(forms.ModelForm):
    """
    Form for submitting completed work
    """
    # Custom field for multiple screenshot uploads
    screenshots = forms.FileField(
        label='Screenshots (Optional)',
        widget=MultipleFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        required=False,
        help_text='Upload multiple PNG/JPG images showing your completed work'
    )
    
    class Meta:
        model = Submission
        fields = ['description', 'file_upload', 'external_link']
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Describe the work you completed...'}),
            'file_upload': forms.FileInput(attrs={'class': 'form-control'}),
            'external_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://... (optional)'}),
        }
        labels = {
            'description': 'Work Description',
            'file_upload': 'Upload File (Optional)',
            'external_link': 'External Link (Optional)',
        }


class DisputeForm(forms.ModelForm):
    """
    Form for creating disputes
    """
    class Meta:
        model = Dispute
        fields = ['reason']
        widgets = {
            'reason': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Explain the reason for this dispute...'}),
        }
        labels = {
            'reason': 'Dispute Reason',
        }


class MessageForm(forms.ModelForm):
    """
    Form for sending messages
    """
    class Meta:
        model = Message
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Type your message...'}),
        }
        labels = {
            'content': 'Message',
        }
