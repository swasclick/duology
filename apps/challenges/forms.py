from datetime import timedelta

from django import forms

from apps.habits.models import Habit

from .models import Challenge


class ChallengeCreateForm(forms.ModelForm):

    habits = forms.ModelMultipleChoiceField(
        queryset=Habit.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
        label="Habits included in this challenge",
    )

    class Meta:
        model = Challenge
        fields = [
            "name",
            "description",
            "challenge_type",
            "start_date",
            "end_date",
            "target",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "e.g. January Consistency Challenge",
            }),
            "description": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Describe the challenge...",
            }),
            "start_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "end_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "target": forms.NumberInput(attrs={
                "min": 1,
                "placeholder": "Enter completion target",
            }),
        }

    def __init__(self, *args, space=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.space = space

        self.fields["end_date"].required = False
        self.fields["target"].required = False

        if space is not None:
            self.fields["habits"].queryset = (
                Habit.objects.filter(
                    space=space,
                    scope=Habit.Scope.SHARED,
                    is_active=True,
                ).order_by("name")
            )

    def clean(self):
        cleaned_data = super().clean()

        challenge_type = cleaned_data.get("challenge_type")
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        target = cleaned_data.get("target")

        if challenge_type == Challenge.Type.PERFECT_WEEK:
            if start_date:
                end_date = start_date + timedelta(days=6)
                cleaned_data["end_date"] = end_date

        elif not end_date:
            self.add_error(
                "end_date",
                "End date is required."
            )

        elif start_date and end_date < start_date:
            self.add_error(
                "end_date",
                "End date cannot be before start date."
            )

        if challenge_type == Challenge.Type.FIRST_TO_TARGET:
            if not target or target <= 0:
                self.add_error(
                    "target",
                    "Enter a positive target."
                )
        else:
            cleaned_data["target"] = None

        return cleaned_data