from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class PasswordCompositionValidator:
    """Require an uppercase letter, a number, and a symbol."""

    def validate(self, password, user=None):
        requirements = []
        if not any(character.isupper() for character in password):
            requirements.append(_('at least one capital letter'))
        if not any(character.isdigit() for character in password):
            requirements.append(_('at least one number'))
        if not any(not character.isalnum() for character in password):
            requirements.append(_('at least one symbol'))
        if requirements:
            raise ValidationError(
                _('Password must contain %(requirements)s.'),
                params={'requirements': ', '.join(requirements)},
                code='password_composition',
            )

    def get_help_text(self):
        return _('Your password must include a capital letter, a number, and a symbol.')
