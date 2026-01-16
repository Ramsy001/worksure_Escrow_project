"""
Views for WorkSure Escrow Platform

This module contains all view logic including:
- Authentication (login, register)
- Dashboards (client, freelancer)
- Job management (create, list, detail, accept)
- Escrow operations (fund, approve, reject)
- Submission handling
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import ListView, DetailView, CreateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q, Sum
from django.utils import timezone
from functools import wraps
from .models import Profile, Job, EscrowTransaction, Submission, Dispute, Message
from .forms import UserRegistrationForm, JobForm, SubmissionForm, DisputeForm, MessageForm
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST
import re
import json
from .mpesa import lipa_na_mpesa_stk_push
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from pathlib import Path
from datetime import datetime
import uuid
from django.contrib.admin.views.decorators import staff_member_required
import logging

logger = logging.getLogger(__name__)


def check_approval(view_func):
    """
    Decorator to check if user is approved before accessing views
    """
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        try:
            profile = request.user.profile
            if not profile.is_approved:
                messages.warning(request, 'Your account is pending admin approval.')
                return render(request, 'core/pending_approval.html')
        except Profile.DoesNotExist:
            messages.error(request, 'Please complete your profile.')
            return redirect('register')
        return view_func(request, *args, **kwargs)
    return wrapper


def home(request):
    """
    Landing page view
    """
    # Show recent open jobs on landing page
    recent_jobs = Job.objects.filter(status='open').order_by('-created_at')[:6]
    context = {
        'recent_jobs': recent_jobs,
    }
    return render(request, 'core/home.html', context)


def register(request):
    """
    User registration view with role selection
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Create profile with selected role
            role = form.cleaned_data.get('role')
            Profile.objects.create(user=user, role=role)
            messages.success(request, f'Account created successfully! Please wait for admin approval.')
            return redirect('login')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'core/register.html', {'form': form})


@login_required
def dashboard(request):
    """
    Dashboard view - redirects based on user role
    """
    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
        
        if profile.role == 'client':
            return redirect('client_dashboard')
        elif profile.role == 'freelancer':
            return redirect('freelancer_dashboard')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')
    
    return redirect('home')


@login_required
def client_dashboard(request):
    """
    Client dashboard view
    Shows posted jobs, escrow status, and pending approvals
    """
    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')
    
    profile = request.user.profile
    if profile.role != 'client':
        messages.error(request, 'Access denied. Client dashboard only.')
        return redirect('dashboard')
    
    # Get client's jobs
    jobs = Job.objects.filter(client=request.user).order_by('-created_at')
    
    # Statistics
    total_jobs = jobs.count()
    open_jobs = jobs.filter(status='open').count()
    in_escrow = jobs.filter(status='in_escrow').count()
    pending_approval = jobs.filter(status='pending_approval').count()
    completed_jobs = jobs.filter(status='released').count()
    
    # Total funds in escrow
    total_escrow = EscrowTransaction.objects.filter(
        job__client=request.user,
        transaction_type='funded',
        job__status__in=['in_escrow', 'in_progress', 'pending_approval']
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    context = {
        'jobs': jobs,
        'total_jobs': total_jobs,
        'open_jobs': open_jobs,
        'in_escrow': in_escrow,
        'pending_approval': pending_approval,
        'completed_jobs': completed_jobs,
        'total_escrow': total_escrow,
    }
    return render(request, 'core/client_dashboard.html', context)


@login_required
def freelancer_dashboard(request):
    """
    Freelancer dashboard view
    Shows available jobs, accepted jobs, and submission status
    """
    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')
    
    profile = request.user.profile
    if profile.role != 'freelancer':
        messages.error(request, 'Access denied. Freelancer dashboard only.')
        return redirect('dashboard')
    
    # Get available jobs (open or in_escrow and not accepted)
    # Jobs can be available if they're open (not funded) or in_escrow (funded but no freelancer)
    available_jobs = Job.objects.filter(
        status__in=['open', 'in_escrow'],
        freelancer__isnull=True
    ).order_by('-created_at')
    
    # Get accepted jobs
    accepted_jobs = Job.objects.filter(freelancer=request.user).order_by('-created_at')
    
    # Statistics
    total_accepted = accepted_jobs.count()
    in_progress = accepted_jobs.filter(status='in_progress').count()
    pending_approval = accepted_jobs.filter(status='pending_approval').count()
    completed = accepted_jobs.filter(status='released').count()
    
    context = {
        'available_jobs': available_jobs,
        'accepted_jobs': accepted_jobs,
        'total_accepted': total_accepted,
        'in_progress': in_progress,
        'pending_approval': pending_approval,
        'completed': completed,
    }
    return render(request, 'core/freelancer_dashboard.html', context)


@login_required
def job_list(request):
    """
    List all available jobs (for freelancers)
    """
    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')
    
    # Get available jobs (open or in_escrow and not accepted)
    jobs = Job.objects.filter(
        status__in=['open', 'in_escrow'],
        freelancer__isnull=True
    ).order_by('-created_at')
    context = {
        'jobs': jobs,
    }
    return render(request, 'core/job_list.html', context)


@login_required
@check_approval
def job_detail(request, pk):
    """
    Job detail view
    """
    job = get_object_or_404(Job, pk=pk)
    can_accept = (
        request.user.profile.role == 'freelancer' and
        job.status in ['open', 'in_escrow'] and
        job.freelancer is None
    )
    can_fund = (
        request.user == job.client and
        job.status in ['open', 'in_escrow'] and
        not job.is_funded
    )
    can_submit = (
        request.user == job.freelancer and
        job.status == 'in_progress'
    )
    can_approve = (
        request.user == job.client and
        job.status == 'pending_approval'
    )
    
    # Check if submission exists
    submission = None
    if hasattr(job, 'submission'):
        submission = job.submission
    
    context = {
        'job': job,
        'can_accept': can_accept,
        'can_fund': can_fund,
        'can_submit': can_submit,
        'can_approve': can_approve,
        'submission': submission,
    }
    return render(request, 'core/job_detail.html', context)


@login_required
def job_create(request):
    """
    Create new job (Client only)
    """
    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')
    
    profile = request.user.profile
    if profile.role != 'client':
        messages.error(request, 'Only clients can create jobs.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.client = request.user
            job.save()
            messages.success(request, 'Job created successfully!')
            return redirect('job_detail', pk=job.pk)
    else:
        form = JobForm()
    
    return render(request, 'core/job_create.html', {'form': form})


@login_required
@check_approval
def job_accept(request, pk):
    """
    Accept a job (Freelancer only)
    """
    job = get_object_or_404(Job, pk=pk)
    profile = request.user.profile
    
    if profile.role != 'freelancer':
        messages.error(request, 'Only freelancers can accept jobs.')
        return redirect('job_detail', pk=pk)
    
    # Job can be accepted if it's open or in_escrow and has no freelancer
    if job.status not in ['open', 'in_escrow'] or job.freelancer:
        messages.error(request, 'This job is no longer available.')
        return redirect('job_detail', pk=pk)
    
    job.freelancer = request.user
    job.status = 'open'  # Still open until funded
    job.save()
    messages.success(request, f'You have accepted the job: {job.title}')
    return redirect('job_detail', pk=pk)


@login_required
def job_start(request, pk):
    """
    Allow the assigned freelancer to mark the job as in_progress once funded.
    """
    job = get_object_or_404(Job, pk=pk)

    if request.user != job.freelancer:
        messages.error(request, 'Only the assigned freelancer can start this job.')
        return redirect('job_detail', pk=pk)

    # Previously required funding; now allow starting even if not funded

    if job.status in ['in_progress', 'pending_approval', 'released', 'disputed']:
        messages.warning(request, 'This job cannot be started in its current state.')
        return redirect('job_detail', pk=pk)

    job.status = 'in_progress'
    job.save()
    messages.success(request, 'Job marked as in progress. You may now submit work.')
    return redirect('job_detail', pk=pk)


@login_required
@check_approval
def job_fund(request, pk):
    """
    Fund a job (Client only) - Simulates escrow funding
    """
    job = get_object_or_404(Job, pk=pk)
    
    if request.user != job.client:
        messages.error(request, 'Only the job owner can fund this job.')
        return redirect('job_detail', pk=pk)
    
    if job.is_funded:
        messages.warning(request, 'This job is already funded.')
        return redirect('job_detail', pk=pk)
    
    if request.method == 'POST':
        # Expect client to provide `phone` to initiate MPesa STK Push
        phone = request.POST.get('phone') or request.POST.get('phone_number')
        if not phone:
            messages.error(request, 'Phone number is required to fund via MPesa.')
            return redirect('job_detail', pk=pk)

        # Initiate STK Push and show user a message; real confirmation happens via callback.
        try:
            resp = lipa_na_mpesa_stk_push(phone, job.budget, account_ref=f'JOB{job.pk}', transaction_desc=f'Escrow funding for job {job.title}')
        except Exception as e:
            messages.error(request, f'Payment initiation failed: {e}')
            return redirect('job_detail', pk=pk)

        # Create a pending EscrowTransaction so we can reconcile on callback
        try:
            merchant_request_id = resp.get('MerchantRequestID') or resp.get('merchantRequestID')
            checkout_request_id = resp.get('CheckoutRequestID') or resp.get('checkoutRequestID')
        except Exception:
            merchant_request_id = None
            checkout_request_id = None

        try:
            EscrowTransaction.objects.create(
                job=job,
                amount=job.budget,
                transaction_type='funded' if resp.get('ResponseCode') in (0, '0') else 'pending',
                reference=checkout_request_id or merchant_request_id or '',
                created_by=job.client,
                notes=f'Initiated STK push to {phone}'
            )
        except Exception as e:
            logger.exception('Failed to create pending EscrowTransaction')

        # resp contains CheckoutRequestID etc. Inform user to complete payment on their phone.
        checkout_id = checkout_request_id or merchant_request_id
        messages.info(request, f'Payment prompt sent to {phone}. Checkout ID: {checkout_id}. Complete payment on your phone to fund the job.')
        return redirect('job_detail', pk=pk)
    
    return render(request, 'core/job_fund.html', {'job': job})


@login_required
@check_approval
def submission_create(request, pk):
    """
    Create work submission (Freelancer only)
    """
    job = get_object_or_404(Job, pk=pk)
    
    if request.user != job.freelancer:
        messages.error(request, 'Only the assigned freelancer can submit work.')
        return redirect('job_detail', pk=pk)
    
    if job.status != 'in_progress':
        messages.error(request, 'Job must be in progress to submit work.')
        return redirect('job_detail', pk=pk)
    
    if hasattr(job, 'submission'):
        messages.warning(request, 'Submission already exists for this job.')
        return redirect('job_detail', pk=pk)
    
    if request.method == 'POST':
        form = SubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            submission = form.save(commit=False)
            submission.job = job
            submission.freelancer = request.user
            submission.save()
            
            # Handle multiple screenshot uploads
            screenshots = request.FILES.getlist('screenshots')
            for screenshot_file in screenshots:
                from .models import SubmissionScreenshot
                SubmissionScreenshot.objects.create(submission=submission, image=screenshot_file)
            
            # Update job status
            job.status = 'pending_approval'
            job.save()
            
            messages.success(request, 'Work submitted successfully! Waiting for client approval.')
            return redirect('job_detail', pk=pk)
    else:
        form = SubmissionForm()
    
    return render(request, 'core/submission_create.html', {'form': form, 'job': job})


@login_required
@check_approval
def submission_approve(request, pk):
    """
    Approve submission and release escrow (Client only)
    """
    job = get_object_or_404(Job, pk=pk)
    
    if request.user != job.client:
        messages.error(request, 'Only the job owner can approve submissions.')
        return redirect('job_detail', pk=pk)
    
    if job.status != 'pending_approval' or not hasattr(job, 'submission'):
        messages.error(request, 'No pending submission to approve.')
        return redirect('job_detail', pk=pk)
    
    if request.method == 'POST':
        # Update submission
        submission = job.submission
        submission.status = 'approved'
        submission.reviewed_at = timezone.now()
        submission.save()
        
        # Create release transaction
        EscrowTransaction.objects.create(
            job=job,
            transaction_type='released',
            amount=job.budget,
            created_by=request.user,
            notes=f'Escrow released after approval for job: {job.title}'
        )
        
        # Update job status
        job.status = 'released'
        job.save()
        
        messages.success(request, f'Submission approved! Escrow of ${job.budget} has been released.')
        return redirect('job_detail', pk=pk)
    
    return render(request, 'core/submission_approve.html', {'job': job})


@login_required
@check_approval
def submission_reject(request, pk):
    """
    Reject submission (Client only)
    """
    job = get_object_or_404(Job, pk=pk)
    
    if request.user != job.client:
        messages.error(request, 'Only the job owner can reject submissions.')
        return redirect('job_detail', pk=pk)
    
    if job.status != 'pending_approval' or not hasattr(job, 'submission'):
        messages.error(request, 'No pending submission to reject.')
        return redirect('job_detail', pk=pk)
    
    if request.method == 'POST':
        feedback = request.POST.get('feedback', '')
        
        # Update submission
        submission = job.submission
        submission.status = 'rejected'
        submission.client_feedback = feedback
        submission.reviewed_at = timezone.now()
        submission.save()
        
        # Update job status back to in_progress
        job.status = 'in_progress'
        job.save()
        
        messages.warning(request, 'Submission rejected. Freelancer can resubmit work.')
        return redirect('job_detail', pk=pk)
    
    return render(request, 'core/submission_reject.html', {'job': job})


@login_required
@check_approval
def dispute_create(request, pk):
    """
    Create a dispute (Client or Freelancer)
    """
    job = get_object_or_404(Job, pk=pk)
    
    if request.user not in [job.client, job.freelancer]:
        messages.error(request, 'Only job participants can create disputes.')
        return redirect('job_detail', pk=pk)
    
    if request.method == 'POST':
        form = DisputeForm(request.POST)
        if form.is_valid():
            dispute = form.save(commit=False)
            dispute.job = job
            dispute.raised_by = request.user
            dispute.save()
            
            # Update job status
            job.status = 'disputed'
            job.save()
            
            messages.warning(request, 'Dispute created. Admin will review and resolve.')
            return redirect('job_detail', pk=pk)
    else:
        form = DisputeForm()
    
    return render(request, 'core/dispute_create.html', {'form': form, 'job': job})


@require_POST
def chatbot(request):
    """Simple rule-based chatbot endpoint. Expects JSON {message: '...'}.

    Returns JSON: {reply: '...'}
    """
    try:
        data = request.body.decode('utf-8')
        # Try simple extraction (handle form-encoded or raw)
        import json
        payload = json.loads(data) if data else {}
    except Exception:
        payload = {}

    message = (payload.get('message') or request.POST.get('message') or '').strip()
    text = message.lower()

    # Basic intents
    if not text:
        reply = "Hi — how can I help you? Ask about posting jobs, funding, or disputes."
    elif re.search(r'hi|hello|hey', text):
        reply = 'Hello! I can help with posting jobs, funding (escrow), submissions, and disputes.'
    elif 'post' in text or 'create' in text and 'job' in text:
        reply = 'To post a job: register as a client, go to Dashboard → Create Job, fill details and submit.'
    elif 'fund' in text or 'escrow' in text:
        reply = 'Clients can fund a job from the job detail page. Funding places the budget in escrow until approval.'
    elif 'approve' in text or 'release' in text:
        reply = 'Clients approve submissions from the job detail page to release escrow to the freelancer.'
    elif 'dispute' in text:
        reply = 'Either party can raise a dispute from the job detail page. Admin will review and resolve it.'
    elif 'contact' in text or 'support' in text:
        reply = 'Contact support at support@example.com. For urgent matters, mark as Dispute in the job.'
    elif 'currency' in text or 'shilling' in text or 'kes' in text:
        reply = 'This site uses Kenyan Shillings (KSh). All amounts display as KSh.'
    else:
        reply = "Sorry — I don't recognize that. Try: 'How do I post a job?', 'How do I fund?', or 'How do I raise a dispute?'."

    return JsonResponse({'reply': reply})


@login_required
@check_approval
def job_delete(request, pk):
    """
    Delete a job (Client only). Shows a confirmation page on GET and
    deletes on POST. Only the job owner can delete the job.
    """
    job = get_object_or_404(Job, pk=pk)

    try:
        profile = request.user.profile
        if not profile.is_approved:
            messages.warning(request, 'Your account is pending admin approval.')
            return render(request, 'core/pending_approval.html')
    except Profile.DoesNotExist:
        messages.error(request, 'Please complete your profile.')
        return redirect('register')

    if request.user != job.client:
        messages.error(request, 'Only the job owner can delete this job.')
        return redirect('job_detail', pk=pk)

    if request.method == 'POST':
        title = job.title
        job.delete()
        messages.success(request, f'Job "{title}" has been deleted.')
        return redirect('client_dashboard')

    return render(request, 'core/job_confirm_delete.html', {'job': job})


@csrf_exempt
@require_POST
def mpesa_callback(request):
    """Handle MPesa STK push callbacks from Safaricom.

    Expected JSON payload structure depends on Safaricom environment. We'll
    defensively parse event fields and, on success, create an EscrowTransaction
    (type 'funded') and mark the related job `is_funded=True`.
    """
    try:
        body = request.body.decode('utf-8')
        payload = json.loads(body) if body else {}
    except Exception:
        logger.exception('Invalid MPesa callback payload')
        return HttpResponse(status=400)

    # Log raw payload for audit/debug
    try:
        logger.info('MPesa callback received: %s', json.dumps(payload))
    except Exception:
        logger.exception('Failed to log MPesa payload')

    # Save raw callback to disk for offline replay/testing
    try:
        callbacks_dir = Path(settings.BASE_DIR) / 'mpesa_callbacks'
        callbacks_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.utcnow().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex}.json"
        with open(callbacks_dir / filename, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        logger.info('Saved MPesa callback to %s', str(callbacks_dir / filename))
    except Exception:
        logger.exception('Failed to save MPesa callback to disk')

    result = payload
    if isinstance(payload, dict) and 'Body' in payload:
        result = payload['Body']
    if isinstance(result, dict) and 'stkCallback' in result:
        result = result['stkCallback']

    merchant_request_id = result.get('MerchantRequestID') or result.get('merchantRequestID')
    checkout_request_id = result.get('CheckoutRequestID') or result.get('checkoutRequestID')
    result_code = None
    callback_metadata = None
    if 'ResultCode' in result:
        try:
            result_code = int(result.get('ResultCode'))
        except Exception:
            result_code = None
    if 'CallbackMetadata' in result:
        callback_metadata = result.get('CallbackMetadata')

    account_reference = None
    # metadata may be list or dict with Item
    items = []
    if isinstance(callback_metadata, dict):
        items = callback_metadata.get('Item') or callback_metadata.get('items') or []
    elif isinstance(callback_metadata, list):
        items = callback_metadata

    for it in items:
        if not isinstance(it, dict):
            continue
        name = it.get('Name') or it.get('name')
        if name and name.lower() in ('accountreference', 'account_reference'):
            account_reference = it.get('Value') or it.get('value')

    if result_code == 0 and account_reference:
        # Try to interpret account_reference as job pk (we send JOB{pk} or just pk)
        try:
            # Prefer matching an existing pending transaction by CheckoutRequestID or MerchantRequestID
            txn = None
            if checkout_request_id:
                txn = EscrowTransaction.objects.filter(reference__iexact=checkout_request_id).first()
            if not txn and merchant_request_id:
                txn = EscrowTransaction.objects.filter(reference__iexact=merchant_request_id).first()

            # Fallback: try to resolve job from AccountReference and match pending txns for that job
            job = None
            try:
                job_pk = int(re.sub(r'[^0-9]', '', str(account_reference)))
                job = Job.objects.get(pk=job_pk)
            except Exception:
                job = None

            if not txn and job:
                txn = EscrowTransaction.objects.filter(job=job).order_by('-created_at').first()

            # If we have a matching txn, update it; otherwise create a funded record
            if txn:
                txn.transaction_type = 'funded'
                txn.reference = txn.reference or (checkout_request_id or merchant_request_id or '')
                txn.notes = (txn.notes or '') + ' | Confirmed via MPesa callback'
                txn.save()
                resolved_job = txn.job
            else:
                resolved_job = job
                if not resolved_job and account_reference:
                    try:
                        resolved_job = Job.objects.get(pk=int(re.sub(r'[^0-9]', '', str(account_reference))))
                    except Exception:
                        resolved_job = None

                if resolved_job:
                    EscrowTransaction.objects.create(
                        job=resolved_job,
                        amount=resolved_job.budget,
                        transaction_type='funded',
                        reference=checkout_request_id or merchant_request_id or '',
                        created_by=resolved_job.client,
                        notes='Confirmed via MPesa callback',
                    )

            # Mark job as funded if resolved
            if resolved_job:
                resolved_job.is_funded = True
                resolved_job.status = 'in_progress'
                resolved_job.save()

            logger.info('MPesa callback processed for account_reference=%s, checkout_id=%s, merchant_id=%s', account_reference, checkout_request_id, merchant_request_id)

        except Exception:
            logger.exception('Error processing MPesa callback')

    return HttpResponse(status=200)


@staff_member_required
def mpesa_callbacks_admin(request):
    """Staff-only view to list, view, download, and delete saved MPesa callback JSON files."""
    callbacks_dir = Path(settings.BASE_DIR) / 'mpesa_callbacks'
    callbacks_dir.mkdir(parents=True, exist_ok=True)

    # Handle actions: view, download, delete
    if request.method == 'POST':
        action = request.POST.get('action')
        filename = request.POST.get('filename')
        if not filename:
            messages.error(request, 'No filename provided.')
            return redirect('mpesa_callbacks_admin')
        target = callbacks_dir / filename
        if not target.exists():
            messages.error(request, 'File not found.')
            return redirect('mpesa_callbacks_admin')

        if action == 'delete':
            try:
                target.unlink()
                messages.success(request, f'Deleted {filename}')
            except Exception as e:
                messages.error(request, f'Failed to delete {filename}: {e}')
            return redirect('mpesa_callbacks_admin')

        if action == 'download':
            try:
                with open(target, 'rb') as fh:
                    resp = HttpResponse(fh.read(), content_type='application/json')
                    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
                    return resp
            except Exception as e:
                messages.error(request, f'Failed to read {filename}: {e}')
                return redirect('mpesa_callbacks_admin')

        if action == 'view':
            try:
                content = target.read_text(encoding='utf-8')
                return render(request, 'admin/mpesa_callback_view.html', {'filename': filename, 'content': content})
            except Exception as e:
                messages.error(request, f'Failed to read {filename}: {e}')
                return redirect('mpesa_callbacks_admin')

        if action == 'view':
            try:
                content = target.read_text(encoding='utf-8')
                return render(request, 'admin/mpesa_callback_view.html', {'filename': filename, 'content': content})
            except Exception as e:
                messages.error(request, f'Failed to read {filename}: {e}')
                return redirect('mpesa_callbacks_admin')

    # GET: list files
    files = sorted([p for p in callbacks_dir.glob('*.json') if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
    files_info = [{'name': p.name, 'size': p.stat().st_size, 'modified': datetime.fromtimestamp(p.stat().st_mtime)} for p in files]
    return render(request, 'admin/mpesa_callbacks_list.html', {'files': files_info})


@login_required
@check_approval
def job_chat(request, pk):
    """
    Chat view for job-related communication between client and freelancer
    """
    job = get_object_or_404(Job, pk=pk)
    
    # Check if user is involved in this job (client or freelancer)
    if request.user != job.client and request.user != job.freelancer:
        messages.error(request, 'You do not have permission to access this chat.')
        return redirect('job_list')
    
    # Determine who the other party is
    if request.user == job.client:
        other_party = job.freelancer
    else:
        other_party = job.client
    
    if not other_party:
        messages.error(request, 'The other party is not assigned to this job yet.')
        return redirect('job_detail', pk=pk)
    
    # Get messages for this job
    chat_messages = Message.objects.filter(job=job).order_by('created_at')
    
    # Mark messages as read
    Message.objects.filter(job=job, receiver=request.user, is_read=False).update(is_read=True)
    
    if request.method == 'POST':
        form = MessageForm(request.POST)
        if form.is_valid():
            message = form.save(commit=False)
            message.job = job
            message.sender = request.user
            message.receiver = other_party
            message.save()
            messages.success(request, 'Message sent successfully!')
            return redirect('job_chat', pk=pk)
    else:
        form = MessageForm()
    
    context = {
        'job': job,
        'messages': chat_messages,
        'other_party': other_party,
        'form': form,
    }
    return render(request, 'core/job_chat.html', context)


@login_required
@check_approval
def chat_list(request):
    """
    List all jobs with active chats for the current user
    """
    # Get all jobs where user is either client or freelancer
    jobs_as_client = Job.objects.filter(client=request.user, freelancer__isnull=False)
    jobs_as_freelancer = Job.objects.filter(freelancer=request.user)
    
    # Combine and get distinct jobs
    all_jobs = (jobs_as_client | jobs_as_freelancer).distinct().order_by('-updated_at')
    
    # Get unread message count for each job
    job_data = []
    for job in all_jobs:
        unread_count = Message.objects.filter(
            job=job,
            receiver=request.user,
            is_read=False
        ).count()
        job_data.append({
            'job': job,
            'unread_count': unread_count,
        })
    
    context = {
        'job_data': job_data,
    }
    return render(request, 'core/chat_list.html', context)
