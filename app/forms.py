from datetime import datetime

from django import forms
from django.utils import timezone

from .models import Assignment


class AssignmentForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['due_date'].widget.attrs['min'] = timezone.localdate().isoformat()

    def clean(self):
        cleaned_data = super().clean()
        due_date = cleaned_data.get('due_date')
        due_time = cleaned_data.get('due_time')
        if due_date and due_time:
            due = timezone.make_aware(datetime.combine(due_date, due_time))
            if due <= timezone.now():
                message = 'Choose a due date and time in the future.'
                self.add_error('due_date', message)
                self.add_error('due_time', message)
        return cleaned_data

    class Meta:
        model = Assignment
        fields = ['title', 'description', 'due_date', 'due_time', 'priority', 'reminder']
        labels = {'title': 'Assignment Title', 'due_date': 'Due Date', 'due_time': 'Due Time'}
        widgets = {
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'due_time': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
        }
