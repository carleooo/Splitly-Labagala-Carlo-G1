from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from expenses.models import Expense, ExpenseGroup
from expenses.services import visible_groups


def dashboard_context(user):
    groups = ExpenseGroup.objects.filter(pk__in=visible_groups(user))
    expenses = Expense.objects.filter(group__in=groups)
    today = timezone.localdate()
    current_month = today.replace(day=1)
    monthly_total = expenses.filter(
        created_at__date__gte=current_month,
        created_at__date__lte=today,
    ).aggregate(total=Sum("amount", default=0))["total"]

    recent_expenses = expenses.select_related("group", "paid_by").order_by(
        "-created_at", "-pk"
    )
    activity = [
        {"record": expense, "title": expense.title, "description": "Expense added"}
        for expense in recent_expenses.filter(created_at__date=today)[:5]
    ] + [
        {"record": group, "title": group.name, "description": "Group created"}
        for group in groups.filter(created_at__date=today).order_by("-created_at", "-pk")[:5]
    ]
    activity.sort(key=lambda event: event["record"].created_at, reverse=True)

    recent_groups = list(
        groups.annotate(member_count=Count("memberships", distinct=True))
        .order_by("-created_at", "-pk")[:4]
    )
    group_totals = dict(
        expenses.filter(group__in=recent_groups)
        .order_by()
        .values("group_id")
        .annotate(total=Sum("amount"))
        .values_list("group_id", "total")
    )
    for group in recent_groups:
        group.expense_total = group_totals.get(group.pk, 0)

    trends = list(
        expenses.annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(total=Sum("amount"))
        .order_by("-month")[:6]
    )
    trends.reverse()

    composition = list(
        expenses.values("group_id", "group__name")
        .annotate(total=Sum("amount"))
        .order_by("-total", "group_id")[:5]
    )
    return {
        "current_month": current_month,
        "monthly_total": monthly_total,
        "recent_expenses": recent_expenses[:5],
        "activity": activity[:5],
        "recent_groups": recent_groups,
        "trends": trends,
        "trend_max": max((entry["total"] for entry in trends), default=0),
        "composition": composition,
        "composition_max": composition[0]["total"] if composition else 0,
    }
