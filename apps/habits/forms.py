
from django import forms

from apps.relationships.models import Space
from .models import Habit


WEEKDAY_CHOICES = [
    ("0", "Monday"),
    ("1", "Tuesday"),
    ("2", "Wednesday"),
    ("3", "Thursday"),
    ("4", "Friday"),
    ("5", "Saturday"),
    ("6", "Sunday"),
]

SCOPE_CHOICES = [
    ("PERSONAL", "Personal"),
    ("SHARED", "Shared"),
]


class HabitFormFields:
    def _configure_space_field(self, user):
        if user is not None:
            self.fields["space"].queryset = (
                Space.objects.filter(members__user=user)
                .distinct()
                .order_by("name", "id")
            )

    def clean(self):
        cleaned_data = super().clean()
        scope = cleaned_data.get("scope")
        space = cleaned_data.get("space")

        if scope == "SHARED" and not space:
            self.add_error("space", "Select a Space for this shared habit.")

        if scope == "PERSONAL":
            cleaned_data["space"] = None

        return cleaned_data


class HabitCreationForm(HabitFormFields, forms.Form):
    name = forms.CharField(max_length=100)
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    scope = forms.ChoiceField(
        choices=SCOPE_CHOICES,
        initial="PERSONAL",
    )
    space = forms.ModelChoiceField(
        queryset=Space.objects.none(),
        required=False,
        empty_label="Select a Space",
    )
    weekdays = forms.MultipleChoiceField(
        choices=WEEKDAY_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._configure_space_field(user)


class HabitEditForm(HabitFormFields, forms.Form):
    name = forms.CharField(max_length=100)
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    scope = forms.ChoiceField(choices=SCOPE_CHOICES)
    space = forms.ModelChoiceField(
        queryset=Space.objects.none(),
        required=False,
        empty_label="Select a Space",
    )
    weekdays = forms.MultipleChoiceField(
        choices=WEEKDAY_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, user=None, habit=None, **kwargs):
        initial = kwargs.setdefault("initial", {})

        if habit is not None and not args and not kwargs.get("data"):
            initial.setdefault("name", habit.name)
            initial.setdefault("description", habit.description)
            initial.setdefault("scope", habit.scope)
            initial.setdefault("space", habit.space_id)

        super().__init__(*args, **kwargs)
        self._configure_space_field(user)
