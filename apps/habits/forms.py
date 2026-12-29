
from django import forms


class HabitCreationForm(forms.Form):
    name = forms.CharField(max_length=100)

    description = forms.CharField(
        required=False,
        widget=forms.Textarea,
    )

    weekdays = forms.MultipleChoiceField(
        choices=[
            (0, "Monday"),
            (1, "Tuesday"),
            (2, "Wednesday"),
            (3, "Thursday"),
            (4, "Friday"),
            (5, "Saturday"),
            (6, "Sunday"),
        ],
        widget=forms.CheckboxSelectMultiple,
    )

    scope = forms.ChoiceField(
        choices=[
            ("PERSONAL", "Personal habit"),
            ("SHARED", "Shared habit"),
        ],
        initial="PERSONAL",
    )


class HabitEditForm(forms.Form):
    name = forms.CharField(max_length=100)

    description = forms.CharField(
        required=False,
        widget=forms.Textarea,
    )

    weekdays = forms.MultipleChoiceField(
        choices=[
            (0, "Monday"),
            (1, "Tuesday"),
            (2, "Wednesday"),
            (3, "Thursday"),
            (4, "Friday"),
            (5, "Saturday"),
            (6, "Sunday"),
        ],
        widget=forms.CheckboxSelectMultiple,
    )
