
from django import forms


class SpaceCreationForm(forms.Form):
    name = forms.CharField(
        max_length=100,
        initial="Our Space",
        widget=forms.TextInput(attrs={
            "placeholder": "Give your Space a name",
        }),
    )
