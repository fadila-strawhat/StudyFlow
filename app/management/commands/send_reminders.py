from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.html import format_html
from django.utils import timezone

from app.models import Assignment


class Command(BaseCommand):
    help = 'Send unsent reminders for unfinished assignments before their deadline.'

    DELIVERY_GRACE = timedelta(minutes=20)

    def handle(self, *args, **options):
        if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            raise CommandError(
                'Configure EMAIL_HOST_USER and EMAIL_HOST_PASSWORD.'
            )

        now = timezone.now()

        candidates = Assignment.objects.filter(
            completed=False,
            reminder_sent_at__isnull=True,
            owner__isnull=False,
            owner__is_active=True,
            due_date__gte=timezone.localdate(),
        ).exclude(
            reminder='none'
        ).exclude(
            owner__email=''
        )

        sent = failed = 0

        for pk in candidates.values_list('pk', flat=True).iterator():
            try:
                with transaction.atomic():
                    assignment = Assignment.objects.select_for_update().get(
                        pk=pk
                    )

                    reminder_at = assignment.get_reminder_time()

                    if (
                        assignment.completed
                        or assignment.reminder_sent_at
                        or reminder_at is None
                        or not (
                            reminder_at - self.DELIVERY_GRACE
                            <= now
                            < assignment.get_due_datetime()
                        )
                    ):
                        continue

                    owner = assignment.owner

                    if not owner or not owner.is_active or not owner.email:
                        continue

                    due_datetime = timezone.localtime(
                        assignment.get_due_datetime()
                    )
                    hour = due_datetime.strftime('%I').lstrip('0') or '12'
                    due = (
                        f'{due_datetime.day} '
                        f'{due_datetime.strftime("%B %Y")} at '
                        f'{hour}:{due_datetime.minute:02d} '
                        f'{due_datetime.strftime("%p")}'
                    )

                    text_message = (
                        f'Hi {owner.username},\n\n'
                        'Just a little reminder from StudyFlow: '
                        f'your assignment "{assignment.title}" '
                        f'is due on {due}.\n\n'
                        "You've got this! Don't let that deadline sneak up on you. \U0001F4DA\n\n"
                        'A little progress today saves a lot of panic tomorrow.\n\n'
                        'Keep going,\n\n'
                        'The StudyFlow Team \u2728'
                    )
                    html_message = format_html(
                        '<p>Hi {},</p>'
                        '<p>Just a little reminder from StudyFlow: your assignment '
                        '<strong>"{}"</strong> is due on <strong>{}</strong>.</p>'
                        "<p>You've got this! Don't let that deadline sneak up on you. \U0001F4DA</p>"
                        '<p><strong>A little progress today saves a lot of panic tomorrow.</strong></p>'
                        '<p>Keep going,<br><br>The StudyFlow Team \u2728</p>',
                        owner.username,
                        assignment.title,
                        due,
                    )

                    count = send_mail(
                        'StudyFlow assignment reminder',
                        text_message,
                        settings.DEFAULT_FROM_EMAIL,
                        [owner.email],
                        html_message=html_message,
                    )

                    if count != 1:
                        raise RuntimeError('Email not accepted')

                    assignment.reminder_sent_at = now
                    assignment.save(update_fields=['reminder_sent_at'])

                    sent += 1

            except Exception:
                failed += 1
                self.stderr.write(
                    f'Reminder delivery failed for assignment {pk}.'
                )

        self.stdout.write(
            f'Sent {sent} reminder(s); failed {failed}.'
        )

        if failed:
            raise CommandError(
                'Some reminders failed; they will retry on the next run.'
            )
