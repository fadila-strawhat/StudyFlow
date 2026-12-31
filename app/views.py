from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.urls import Resolver404, resolve, reverse
from django.views.decorators.http import require_POST
from urllib.parse import urlsplit

from django.contrib.auth.models import User
from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Assignment
from .forms import AssignmentForm
from django.db.models import Case, When, Value, IntegerField


class StudyFlowLoginView(LoginView):
    """Return safely home when login interrupted a POST-only card action."""

    def get_success_url(self):
        redirect_url = self.get_redirect_url()
        if redirect_url:
            try:
                target = resolve(urlsplit(redirect_url).path)
            except Resolver404:
                pass
            else:
                if target.url_name in {'complete_assignment', 'delete_assignment'}:
                    messages.info(
                        self.request,
                        'You are signed in. Click the assignment action again to finish.',
                    )
                    return reverse('home')
        return super().get_success_url()

def home(request):
    assignments = (
        Assignment.objects.filter(owner=request.user)
        if request.user.is_authenticated else Assignment.objects.none()
    )

    sort_by = request.GET.get('sort', 'due_date')

    if sort_by == 'priority':
        assignments = assignments.annotate(
            priority_order=Case(
                When(priority__iexact='high', then=Value(1)),
                When(priority__iexact='medium', then=Value(2)),
                When(priority__iexact='low', then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            )
        ).order_by('priority_order', 'due_date', 'due_time')
    elif sort_by == 'completed':
        assignments = assignments.filter(completed=True).order_by('due_date', 'due_time')
    else:
        sort_by = 'due_date'
        assignments = assignments.order_by('due_date', 'due_time')

    return render(request, 'home.html', {
        'assignments': assignments,
        'sort_by': sort_by,
    })

@login_required(login_url='login')
def assignment(request):
    form = AssignmentForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        new_assignment = form.save(commit=False)
        new_assignment.owner = request.user
        new_assignment.save()
        return redirect('home')
    return render(request, 'assignment.html', {'form': form})

@login_required(login_url='login')
@require_POST
def complete_assignment(request, id):

    assignment = get_object_or_404(Assignment, id=id, owner=request.user)

    assignment.completed = not assignment.completed
    assignment.save(update_fields=['completed'])

    return redirect('home')

@login_required(login_url='login')
@require_POST
def delete_assignment(request, id):

    assignment = get_object_or_404(Assignment, id=id, owner=request.user)

    assignment.delete()

    return redirect('home')

@login_required(login_url='login')
def edit_assignment(request, id):
    assignment = get_object_or_404(Assignment, id=id, owner=request.user)
    form = AssignmentForm(
        request.POST if request.method == 'POST' else None, instance=assignment
    )
    if request.method == 'POST' and form.is_valid():
        if {'due_date', 'due_time', 'reminder'} & set(form.changed_data):
            form.instance.reminder_sent_at = None
        form.save()
        return redirect('home')
    return render(request, 'edit_assignment.html', {
        'assignment': assignment,
        'form': form,
    })

def signup(request):

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not all([username, email, password, confirm_password]):
            return render(request, 'signup.html', {
                'error': 'Please fill in all fields.'
            })

        if password != confirm_password:
            return render(request, 'signup.html', {
                'error': 'Passwords do not match.'
            })

        user = User(username=username, email=email)
        try:
            validate_password(password, user=user)
        except ValidationError as error:
            return render(request, 'signup.html', {
                'error': ' '.join(error.messages),
            })

        if User.objects.filter(username=username).exists():
            return render(request, 'signup.html', {
                'error': 'That username is already taken.'
            })

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        login(
            request,
            user,
            backend='django.contrib.auth.backends.ModelBackend',
        )
        return redirect('home')

    return render(request, 'signup.html')
