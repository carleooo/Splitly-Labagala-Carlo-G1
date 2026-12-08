from decimal import Decimal
from io import StringIO
import os
from secrets import token_urlsafe
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.dashboard import dashboard_context
from expenses.management.commands.seed_demo import MARKER, USERS, account_candidates, demo_email
from expenses.models import Expense, ExpenseGroup, ExpenseShare, GroupMembership


class SeedDemoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ordinary = get_user_model().objects.create_user("non_demo_fixture", email="ordinary@example.test")
        cls.ordinary_group = ExpenseGroup.objects.create(
            name="College Project", description="An unrelated group with the same name.", created_by=cls.ordinary,
        )
        GroupMembership.objects.create(group=cls.ordinary_group, user=cls.ordinary)
        cls.ordinary_expense = Expense.objects.create(
            group=cls.ordinary_group, title="Unrelated expense", amount=Decimal("9.00"),
            created_by=cls.ordinary, paid_by=cls.ordinary,
        )

    def setUp(self):
        self.passwords = {
            "SPLITLY_DEMO_MEMBER_PASSWORD": token_urlsafe(24),
            "SPLITLY_DEMO_ADMIN_PASSWORD": token_urlsafe(24),
        }

    def command(self, *args):
        output = StringIO()
        with patch.dict(os.environ, self.passwords):
            call_command("seed_demo", *args, stdout=output)
        self.assertTrue(all(password not in output.getvalue() for password in self.passwords.values()))
        return output.getvalue()

    def test_preview_is_read_only_and_needs_no_password(self):
        self.passwords = {}
        for args in ((), ("--dry-run",)):
            self.assertIn("Dry run. No records changed.", self.command(*args))
        self.assertFalse(account_candidates().exists())
        self.assertFalse(ExpenseGroup.objects.filter(description__startswith=MARKER).exists())

    def test_creation_and_repeat_preserve_existing_password_and_unrelated_data(self):
        output = self.command("--apply", "--as-of", timezone.localdate().isoformat())
        self.assertIn("10 accounts, 6 groups, 33 memberships, 60 expenses, 330 shares", output)
        users = account_candidates()
        member = users.get(username=USERS[0][0])
        original_hash = member.password
        self.assertTrue(member.check_password(self.passwords["SPLITLY_DEMO_MEMBER_PASSWORD"]))
        self.assertNotEqual(member.password, self.passwords["SPLITLY_DEMO_MEMBER_PASSWORD"])
        self.assertFalse(users.get(username=USERS[2][0]).has_usable_password())

        self.passwords = {"SPLITLY_DEMO_MEMBER_PASSWORD": token_urlsafe(24)}
        self.assertIn("Already seeded.", self.command("--apply"))
        member.refresh_from_db()
        self.assertEqual(member.password, original_hash)
        self.assertEqual(users.count(), 10)
        self.assertEqual(ExpenseGroup.objects.count(), 7)
        self.assertEqual(GroupMembership.objects.count(), 34)
        self.assertEqual(Expense.objects.count(), 61)
        self.assertEqual(ExpenseShare.objects.count(), 330)
        self.ordinary_group.refresh_from_db()
        self.ordinary_expense.refresh_from_db()
        self.assertEqual(self.ordinary_group.description, "An unrelated group with the same name.")
        self.assertEqual(self.ordinary_expense.amount, Decimal("9.00"))

    def test_reserved_username_or_email_collision_does_not_change_records(self):
        model = get_user_model()
        for username, email in (
            (USERS[0][0].upper(), "unrelated@example.test"),
            ("other_fixture", demo_email(USERS[1][0]).upper()),
        ):
            with self.subTest(username=username):
                collision = model.objects.create_user(username=username, email=email)
                original_email = collision.email
                with self.assertRaisesRegex(CommandError, "collide"):
                    self.command("--apply")
                collision.refresh_from_db()
                self.assertEqual(collision.email, original_email)
                self.assertFalse(ExpenseGroup.objects.filter(description__startswith=MARKER).exists())
                collision.delete()

    def test_changed_or_ambiguous_group_dataset_is_never_repaired(self):
        self.command("--apply")
        group = ExpenseGroup.objects.get(description__startswith=MARKER, name="College Project")
        ExpenseGroup.objects.create(name=group.name, description=group.description, created_by=group.created_by)
        with self.assertRaisesRegex(CommandError, "collide"):
            self.command("--apply")
        self.assertEqual(ExpenseGroup.objects.filter(description__startswith=MARKER).count(), 7)
        self.assertEqual(ExpenseShare.objects.count(), 330)

    def test_failure_rolls_back_users_groups_memberships_and_expenses(self):
        with patch("expenses.management.commands.seed_demo.split_expense_equally", side_effect=IntegrityError("fixture")):
            with self.assertRaisesRegex(CommandError, "No demo changes were committed"):
                self.command("--apply")
        self.assertFalse(account_candidates().exists())
        self.assertEqual(ExpenseGroup.objects.count(), 1)
        self.assertEqual(GroupMembership.objects.count(), 1)
        self.assertEqual(Expense.objects.count(), 1)

    def test_password_requirements_prevent_incomplete_initial_creation(self):
        self.passwords = {
            "SPLITLY_DEMO_MEMBER_PASSWORD": "123",
            "SPLITLY_DEMO_ADMIN_PASSWORD": token_urlsafe(24),
        }
        with self.assertRaisesRegex(CommandError, "failed Django password validation"):
            self.command("--apply")
        self.passwords = {}
        with self.assertRaisesRegex(CommandError, "distinct"):
            self.command("--apply")
        self.assertFalse(account_candidates().exists())

    def test_both_roles_see_demo_data_and_creator_permissions_still_apply(self):
        self.command("--apply")
        member, admin = [account_candidates().get(username=user[0]) for user in USERS[:2]]
        self.assertTrue(self.client.login(username=member.username, password=self.passwords["SPLITLY_DEMO_MEMBER_PASSWORD"]))
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("member_dashboard"))
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
        context = dashboard_context(member)
        self.assertGreater(context["monthly_total"], 0)
        self.assertGreaterEqual(len(context["trends"]), 3)
        self.assertEqual(len(context["recent_expenses"]), 5)
        self.assertEqual(len(context["activity"]), 5)
        group = ExpenseGroup.objects.get(description__startswith=MARKER, name="College Project")
        self.assertContains(self.client.get(reverse("expenses:group_detail", args=[group.pk])), member.username)
        response = self.client.get(reverse("expenses:expense_list", args=[group.pk]))
        self.assertContains(response, "Final deck printing")
        self.assertContains(response, "33.34")
        expense = group.expenses.get(title="Final deck printing")
        self.assertEqual(expense.created_by, member)
        edit = reverse("expenses:expense_edit", args=[group.pk, expense.pk])
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.assertEqual(self.client.get(reverse("expenses:group_detail", args=[self.ordinary_group.pk])).status_code, 404)
        self.client.logout()
        self.assertTrue(self.client.login(username=admin.username, password=self.passwords["SPLITLY_DEMO_ADMIN_PASSWORD"]))
        self.assertFalse(admin.is_superuser)
        self.assertFalse(admin.is_staff)
        self.assertEqual(admin.role, "admin")
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("admin_dashboard"))
        self.assertNotContains(self.client.get(reverse("admin_dashboard")), "Open Django Admin")
        self.assertEqual(self.client.get(reverse("member_dashboard")).status_code, 403)
        self.assertRedirects(
            self.client.get(reverse("admin:index")),
            reverse("admin:login") + "?next=/admin/",
        )
        self.assertEqual(self.client.get(edit).status_code, 404)

    def test_every_expense_has_exact_stored_shares_for_its_members(self):
        self.command("--apply")
        groups = ExpenseGroup.objects.filter(description__startswith=MARKER)
        self.assertEqual({group.memberships.count() for group in groups}, {3, 4, 5, 6, 7, 8})
        for group in groups:
            member_ids = set(group.memberships.values_list("user_id", flat=True))
            self.assertEqual(group.expenses.count(), 10)
            for expense in group.expenses.all():
                shares = list(expense.shares.order_by("user_id").values_list("user_id", "amount_owed"))
                self.assertEqual({pk for pk, _ in shares}, member_ids)
                self.assertIn(expense.paid_by_id, member_ids)
                self.assertIn(expense.created_by_id, member_ids)
                self.assertEqual(sum(amount for _, amount in shares), expense.amount)
        expense = Expense.objects.get(title="Final deck printing")
        self.assertEqual(list(expense.shares.order_by("user_id").values_list("amount_owed", flat=True)), [
            Decimal("33.34"), Decimal("33.34"), Decimal("33.33"),
        ])
