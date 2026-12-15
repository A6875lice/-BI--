"""Формы публичных обращений: обратная связь и заявка корпорации."""
from django import forms
from django.core.exceptions import ValidationError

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
            "inn",
            "contact_person",
            "email",
            "phone",
            "program",
            "listeners_file",
            "comment",
        ]
        widgets = {
            "organization": forms.TextInput(attrs={"class": "form-control"}),
            "inn": forms.TextInput(attrs={"class": "form-control"}),
            "contact_person": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "program": forms.Select(attrs={"class": "form-select"}),
            "listeners_file": forms.FileInput(attrs={"class": "form-control"}),
            "comment": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def clean_inn(self):
        inn = self.cleaned_data["inn"]
        if not inn.isdigit():
            raise ValidationError("ИНН должен состоять из цифр.")
        if len(inn) not in (10, 12):
            raise ValidationError("ИНН должен содержать 10 или 12 цифр.")
        return inn
