from django import forms

from .models import CorporateRequest, FeedbackMessage


class TelInput(forms.TextInput):
    input_type = "tel"


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = FeedbackMessage
        fields = ["name", "email", "phone", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": TelInput(attrs={"class": "form-control", "placeholder": "+7 900 000-00-00"}),
            "subject": forms.TextInput(attrs={"class": "form-control"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }


class CorporateRequestForm(forms.ModelForm):
    class Meta:
        model = CorporateRequest
        fields = [
            "organization",
            "contact_person",
            "email",
            "phone",
            "program",
            "comment",
        ]
        widgets = {
            "organization": forms.TextInput(attrs={"class": "form-control"}),
            "contact_person": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "program": forms.Select(attrs={"class": "form-select"}),
            "comment": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }
