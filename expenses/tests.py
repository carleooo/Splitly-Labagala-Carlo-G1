from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .forms import ExpenseForm, ExpenseGroupForm
from .models import (
    Expense,
    ExpenseGroup,
    ExpenseShare,
    GroupMembership,
)
from .services import split_expense_equally

User = get_user_model()


class CoreFeatureTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username="pd3_owner",
            password="TestPassword123!",
        )
        cls.member = User.objects.create_user(
            username="pd3_member",
            password="TestPassword123!",
        )
        cls.outsider = User.objects.create_user(
            username="pd3_outsider",
            password="TestPassword123!",
        )

        cls.group = ExpenseGroup.objects.create(
            name="PD3 Test Group",
            created_by=cls.owner,
        )

        GroupMembership.objects.create(
            group=cls.group,
            user=cls.owner,
        )
        GroupMembership.objects.create(
            group=cls.group,
            user=cls.member,
        )

    def test_01_valid_group_form(self):
        form = ExpenseGroupForm(data={"name": "Vacation", "description": "Trip"})
        self.assertTrue(form.is_valid())

    def test_02_invalid_group_name(self):
        form = ExpenseGroupForm(data={"name": "AB", "description": ""})
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_03_zero_expense_rejected(self):
        form = ExpenseForm(
            data={
                "title": "Dinner",
                "amount": "0.00",
                "paid_by": self.owner.pk,
            },
            group=self.group,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_04_nonmember_payer_rejected(self):
        form = ExpenseForm(
            data={
                "title": "Dinner",
                "amount": "100.00",
                "paid_by": self.outsider.pk,
            },
            group=self.group,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("paid_by", form.errors)

    def test_05_valid_equal_splitting(self):
        expense = Expense.objects.create(
            group=self.group,
            title="Dinner",
            amount=Decimal("300.00"),
            paid_by=self.owner,
            created_by=self.owner,
        )

        split_expense_equally(expense)

        shares = list(ExpenseShare.objects.filter(expense=expense))

        self.assertEqual(len(shares), 2)
        self.assertEqual(
            sum(s.amount_owed for s in shares),
            Decimal("300.00"),
        )
        self.assertTrue(all(s.amount_owed == Decimal("150.00") for s in shares))

    def test_06_centavo_rounding(self):
        third = User.objects.create_user(
            username="pd3_third",
            password="TestPassword123!",
        )

        GroupMembership.objects.create(
            group=self.group,
            user=third,
        )

        expense = Expense.objects.create(
            group=self.group,
            title="Snacks",
            amount=Decimal("100.00"),
            paid_by=self.owner,
            created_by=self.owner,
        )

        split_expense_equally(expense)

        amounts = list(
            ExpenseShare.objects.filter(expense=expense).values_list(
                "amount_owed", flat=True
            )
        )

        self.assertEqual(len(amounts), 3)
        self.assertEqual(sum(amounts), Decimal("100.00"))
        self.assertEqual(
            sorted(amounts),
            [
                Decimal("33.33"),
                Decimal("33.33"),
                Decimal("33.34"),
            ],
        )

    def test_07_login_required(self):
        response = self.client.get(reverse("expenses:group_list"))
        self.assertEqual(response.status_code, 302)

    def test_08_outsider_cannot_access_group(self):
        self.client.force_login(self.outsider)

        response = self.client.get(
            reverse(
                "expenses:group_detail",
                args=[self.group.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_09_outsider_cannot_delete_expense(self):
        expense = Expense.objects.create(
            group=self.group,
            title="Private Dinner",
            amount=Decimal("200.00"),
            paid_by=self.owner,
            created_by=self.owner,
        )

        self.client.force_login(self.outsider)

        response = self.client.post(
            reverse(
                "expenses:expense_delete",
                args=[self.group.pk, expense.pk],
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Expense.objects.filter(pk=expense.pk).exists())

    def test_10_duplicate_membership_blocked(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                GroupMembership.objects.create(
                    group=self.group,
                    user=self.member,
                )

        self.assertEqual(
            GroupMembership.objects.filter(
                group=self.group,
                user=self.member,
            ).count(),
            1,
        )
