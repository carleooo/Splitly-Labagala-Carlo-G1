
from decimal import Decimal

from django import forms

from .models import (
    Expense,
    ExpenseGroup,
    GroupMembership,
)


# ========================================
# GROUP FORM
# ========================================

class ExpenseGroupForm(forms.ModelForm):
    class Meta:
        model = ExpenseGroup
        fields = ["name", "description"]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. College Friends",
                "maxlength": 100,
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "What is this group for?",
                "rows": 3,
            }),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        if len(name) < 3:
            raise forms.ValidationError(
                "Group name must contain at least 3 characters."
            )

        return name


# ========================================
# ADD GROUP MEMBER FORM
# ========================================

class AddGroupMemberForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter an existing Splitly username",
        }),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()

        if not username:
            raise forms.ValidationError(
                "Please enter a username."
            )

        return username


# ========================================
# EXPENSE FORM
# ========================================

class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["title", "amount", "paid_by"]

        widgets = {
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Dinner at Jollibee",
            }),
            "amount": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "0.00",
                "min": "0.01",
                "step": "0.01",
            }),
            "paid_by": forms.Select(attrs={
                "class": "form-control",
            }),
        }

    def __init__(self, *args, group, **kwargs):
        super().__init__(*args, **kwargs)

        member_ids = GroupMembership.objects.filter(
            group=group
        ).values_list("user_id", flat=True)

        self.fields["paid_by"].queryset = (
            self.fields["paid_by"]
            .queryset.filter(pk__in=member_ids)
            .order_by("username")
        )

        self.fields["paid_by"].label = "Paid By"

    def clean_title(self):
        title = self.cleaned_data["title"].strip()

        if not title:
            raise forms.ValidationError(
                "Expense title cannot be empty."
            )

        return title

    def clean_amount(self):
        amount = self.cleaned_data["amount"]

        if amount < Decimal("0.01"):
            raise forms.ValidationError(
                "Expense amount must be at least ₱0.01."
            )

        return amount
