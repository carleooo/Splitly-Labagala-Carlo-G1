"""Create or validate the isolated, explicitly identified Splitly demo dataset."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.utils import timezone

from expenses.forms import ExpenseForm, ExpenseGroupForm
from expenses.models import Expense, ExpenseGroup, GroupMembership
from expenses.services import split_expense_equally


MARKER = "[Splitly demo v1] "
USERS = (
    ("splitly_demo_member", "Mika", "Santos"),
    ("splitly_demo_admin", "Rafael", "Navarro"),
    ("splitly_demo_member02", "Alyssa", "Reyes"),
    ("splitly_demo_member03", "Joaquin", "Flores"),
    ("splitly_demo_member04", "Bea", "Torres"),
    ("splitly_demo_member05", "Enzo", "Cruz"),
    ("splitly_demo_member06", "Lia", "Mendoza"),
    ("splitly_demo_member07", "Marco", "Aquino"),
    ("splitly_demo_member08", "Nina", "Garcia"),
    ("splitly_demo_member09", "Paolo", "Villanueva"),
)
DAYS_AGO = (0, 4, 12, 23, 31, 41, 52, 62, 75, 88)
# The first member is the owner. Remaining entries index USERS.
GROUPS = (
    (
        "College Project", "Shared costs for a campus design presentation and prototype.",
        (2, 0, 1),
        (
            ("Final deck printing", "100.01"), ("Foam board and mounting tape", "286.50"),
            ("Photocopies for adviser review", "72.25"), ("Prototype wiring and LEDs", "418.75"),
            ("Campus coffee during rehearsal", "315.00"), ("Illustration board and markers", "198.90"),
            ("Jeepney rides to the print shop", "96.00"), ("Presentation folders", "145.80"),
            ("Prototype acrylic sheets", "472.99"), ("Initial research handouts", "83.40"),
        ),
    ),
    (
        "Food Trips", "Weekend meals and coffee with friends around Cebu.",
        (3, 0, 1, 8),
        (
            ("Silog breakfast", "365.75"), ("Lechon dinner", "1268.50"),
            ("Iced coffee and ensaymada", "612.35"), ("Puso and barbecue", "785.00"),
            ("Milk tea and fries", "568.90"), ("Carinderia lunch", "437.25"),
            ("Seafood paluto", "1584.80"), ("Pandesal and hot chocolate", "248.00"),
            ("Halo-halo after class", "398.50"), ("Dim sum merienda", "705.95"),
        ),
    ),
    (
        "Barkada Outing", "A day out with beach activities, meals and shared transport.",
        (4, 0, 1, 6, 9),
        (
            ("Beach cottage rental", "940.50"), ("Grilled lunch ingredients", "1120.75"),
            ("Entrance fees", "625.00"), ("Van fuel contribution", "1085.49"),
            ("Drinks and ice", "372.25"), ("Snorkel rentals", "875.00"),
            ("Parking near the beach", "150.00"), ("Bakery snacks", "332.60"),
            ("Picnic supplies", "263.35"), ("Ferry tickets", "1135.99"),
        ),
    ),
    (
        "Apartment Expenses", "Utilities, groceries and household staples for the flat.",
        (5, 0, 1, 3, 7, 8),
        (
            ("Weekend grocery run", "2148.65"), ("Electricity bill", "2917.43"),
            ("Water bill", "564.75"), ("Laundry detergent and dish soap", "461.25"),
            ("Shared internet bill", "1499.00"), ("Rice and pantry staples", "1098.90"),
            ("Refill drinking water", "225.50"), ("Kitchen cleaning supplies", "386.35"),
            ("LPG cylinder refill", "1018.00"), ("Bathroom essentials", "448.95"),
        ),
    ),
    (
        "Road Trip", "Shared bookings and travel expenses for a weekend loop through Cebu.",
        (6, 0, 1, 2, 4, 8, 9),
        (
            ("Fuel top-up in Carcar", "1840.45"), ("Guesthouse accommodation", "4875.00"),
            ("Mountain viewpoint entrance", "840.00"), ("Lunch at a roadside eatery", "1356.75"),
            ("Coffee at the rest stop", "749.80"), ("Toll and parking", "312.25"),
            ("Market snacks and fruit", "432.39"), ("Museum entrance tickets", "1120.00"),
            ("Breakfast before departure", "959.50"), ("Reserve van deposit", "2475.95"),
        ),
    ),
    (
        "Christmas Celebration", "Early planning and supplies for a shared Christmas dinner.",
        (7, 0, 1, 2, 3, 5, 8, 9),
        (
            ("Dinner catering deposit", "3249.95"), ("Christmas lights and garlands", "826.50"),
            ("Fruit salad ingredients", "960.45"), ("Party table supplies", "554.80"),
            ("Gift wrapping and ribbons", "318.75"), ("Group photo prints", "273.25"),
            ("Cake reservation", "1125.00"), ("Pancit and lumpia deposit", "1749.50"),
            ("Games and raffle prizes", "689.99"), ("Venue reservation", "2500.75"),
        ),
    ),
)


def demo_email(username):
    return f"{username}@demo.splitly.example"


def account_candidates():
    """Read-only lookup for any reserved username or email, case-insensitively."""
    query = Q()
    for username, *_ in USERS:
        query |= Q(username__iexact=username) | Q(email__iexact=demo_email(username))
    return get_user_model().objects.filter(query).order_by("pk")


def demo_identity(index):
    username, first_name, last_name = USERS[index]
    return dict(
        username=username, email=demo_email(username), first_name=first_name,
        last_name=last_name, role="admin" if index == 1 else "member",
        is_staff=index == 1, is_superuser=index == 1, is_active=True,
    )


def demo_timestamp(anchor, days_ago, hour):
    return timezone.make_aware(datetime.combine(anchor - timedelta(days=days_ago), time(hour)))


def expense_plan(samples, members, anchor, group_index):
    for index, ((title, price), days_ago) in enumerate(zip(samples, DAYS_AGO, strict=True)):
        yield (
            title, Decimal(price), members[index % len(members)],
            members[(index + 1) % len(members)], demo_timestamp(anchor, days_ago, 9 + group_index),
        )


def counts():
    return (
        len(USERS), len(GROUPS), sum(len(group[2]) for group in GROUPS),
        sum(len(group[3]) for group in GROUPS),
        sum(len(group[2]) * len(group[3]) for group in GROUPS),
    )


def create_users():
    passwords = (
        os.environ.get("SPLITLY_DEMO_MEMBER_PASSWORD"),
        os.environ.get("SPLITLY_DEMO_ADMIN_PASSWORD"),
    )
    if not all(password and password.strip() for password in passwords) or passwords[0] == passwords[1]:
        raise CommandError("Set distinct member and administrator demo password environment variables.")
    model = get_user_model()
    for index, password in enumerate(passwords):
        try:
            validate_password(password, user=model(**demo_identity(index)))
        except ValidationError:
            raise CommandError("A demo password failed Django password validation.") from None
    users = []
    for index in range(len(USERS)):
        identity = demo_identity(index)
        password = passwords[index] if index < len(passwords) else None
        method = model.objects.create_superuser if index == 1 else model.objects.create_user
        users.append(method(password=password, **identity))
    return users


def create_dataset(anchor):
    users = create_users()
    for group_index, (name, description, indexes, samples) in enumerate(GROUPS):
        members = [users[index] for index in indexes]
        form = ExpenseGroupForm({"name": name, "description": MARKER + description})
        if not form.is_valid():
            raise CommandError("A demo group failed application validation.")
        group = form.save(commit=False)
        group.created_by = members[0]
        group.save()
        created = demo_timestamp(anchor, 90, 8 + group_index)
        ExpenseGroup.objects.filter(pk=group.pk).update(created_at=created)
        for user in members:
            membership = GroupMembership.objects.create(group=group, user=user)
            GroupMembership.objects.filter(pk=membership.pk).update(joined_at=created)
        for title, amount, payer, creator, timestamp in expense_plan(samples, members, anchor, group_index):
            form = ExpenseForm({"title": title, "amount": amount, "paid_by": payer.pk}, group=group)
            if not form.is_valid():
                raise CommandError("A demo expense failed application validation.")
            expense = form.save(commit=False)
            expense.group = group
            expense.created_by = creator
            expense.save()
            Expense.objects.filter(pk=expense.pk).update(created_at=timestamp)
            split_expense_equally(expense)


def existing_dataset(users, groups, requested_anchor):
    """Accept only a complete, unambiguous dataset. Existing rows are never updated."""
    collision = "Reserved demo records collide with an incomplete or changed dataset. No records were changed."
    if len(users) != len(USERS) or len(groups) != len(GROUPS):
        raise CommandError(collision)
    for index, user in enumerate(users):
        if any(getattr(user, field) != value for field, value in demo_identity(index).items()):
            raise CommandError(collision)
    by_name = {group.name: group for group in groups}
    if set(by_name) != {group[0] for group in GROUPS}:
        raise CommandError(collision)
    anchor = timezone.localdate(by_name[GROUPS[0][0]].created_at) + timedelta(days=90)
    if requested_anchor is not None and anchor != requested_anchor:
        raise CommandError("An existing dataset uses a different anchor date. No records were changed.")

    for group_index, (name, description, indexes, samples) in enumerate(GROUPS):
        group = by_name[name]
        members = [users[index] for index in indexes]
        member_ids = {member.pk for member in members}
        created = demo_timestamp(anchor, 90, 8 + group_index)
        if (group.created_by_id, group.description, group.created_at) != (members[0].pk, MARKER + description, created):
            raise CommandError(collision)
        if set(group.memberships.values_list("user_id", "joined_at")) != {(pk, created) for pk in member_ids}:
            raise CommandError(collision)

        expenses = list(group.expenses.prefetch_related("shares"))
        by_title = {expense.title: expense for expense in expenses}
        if len(expenses) != len(samples) or len(by_title) != len(samples):
            raise CommandError(collision)
        for title, amount, payer, creator, timestamp in expense_plan(samples, members, anchor, group_index):
            expense = by_title.get(title)
            if expense is None or (
                expense.amount, expense.paid_by_id, expense.created_by_id, expense.created_at
            ) != (amount, payer.pk, creator.pk, timestamp):
                raise CommandError(collision)
            shares = list(expense.shares.all())
            if {share.user_id for share in shares} != member_ids or sum(share.amount_owed for share in shares) != amount:
                raise CommandError(collision)
    return anchor


class Command(BaseCommand):
    help = "Preview or explicitly create Splitly's fictional demonstration dataset."

    def add_arguments(self, parser):
        action = parser.add_mutually_exclusive_group()
        action.add_argument("--dry-run", action="store_true", help="Preview counts without writing (default).")
        action.add_argument("--apply", action="store_true", help="Create the dataset in the configured database.")
        parser.add_argument("--as-of", type=date.fromisoformat, help="Anchor date in YYYY-MM-DD format.")

    def handle(self, *args, **options):
        requested = options["as_of"]
        today = timezone.localdate()
        if requested is not None and requested > today:
            raise CommandError("The demo anchor date cannot be in the future.")
        try:
            with transaction.atomic():
                users = list(account_candidates())
                groups = list(ExpenseGroup.objects.filter(
                    Q(description__startswith=MARKER) | Q(created_by__in=users),
                ))
                if users or groups:
                    anchor = existing_dataset(users, groups, requested)
                    status = "Already seeded. No records changed."
                else:
                    anchor = requested or today
                    if options["apply"]:
                        create_dataset(anchor)
                        status = "Demo dataset created."
                    else:
                        status = "Dry run. No records changed."
        except DatabaseError:
            raise CommandError("Database operation failed. No demo changes were committed.") from None

        accounts, groups, memberships, expenses, shares = counts()
        self.stdout.write(
            f"{status} Anchor: {anchor}. Dataset: {accounts} accounts, {groups} groups, "
            f"{memberships} memberships, {expenses} expenses, {shares} shares."
        )
