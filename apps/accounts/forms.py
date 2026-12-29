
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegistrationForm(UserCreationForm):

    class Meta:
        model = User

        fields = [
            "username",
            "email",
            "display_name",
        ]

        widgets = {
            "username": forms.TextInput(
                attrs={"placeholder": "Choose a username"}
            ),
            "email": forms.EmailInput(
                attrs={"placeholder": "Enter your email"}
            ),
            "display_name": forms.TextInput(
                attrs={"placeholder": "Your display name"}
            ),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email
