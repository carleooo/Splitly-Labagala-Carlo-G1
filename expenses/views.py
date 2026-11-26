
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    ExpenseForm,
    ExpenseGroupForm,
    AddGroupMemberForm,
)
from .models import Expense, ExpenseGroup, GroupMembership
from .services import split_expense_equally


User = get_user_model()


# ========================================
# GROUP MANAGEMENT
# ========================================

@login_required
def group_list(request):
    groups = (
        ExpenseGroup.objects.filter(
            Q(created_by=request.user)
            | Q(memberships__user=request.user)
        )
        .distinct()
        .select_related("created_by")
        .order_by("-created_at")
    )

    return render(
        request,
        "expenses/group_list.html",
        {
            "groups": groups,
        },
    )


@login_required
def group_create(request):
    if request.method == "POST":
        form = ExpenseGroupForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                group = form.save(commit=False)
                group.created_by = request.user
                group.save()

                GroupMembership.objects.create(
                    group=group,
                    user=request.user,
                )

            messages.success(
                request,
                "Expense group created successfully!",
            )

            return redirect(
                "expenses:group_detail",
                pk=group.pk,
            )

        else:
            messages.error(
                request,
                "Group creation failed. Please correct the errors below.",
            )

    else:
        form = ExpenseGroupForm()

    return render(
        request,
        "expenses/group_form.html",
        {
            "form": form,
            "page_title": "Create Expense Group",
            "button_text": "Create Group",
        },
    )


@login_required
def group_detail(request, pk):
    group = get_object_or_404(
        ExpenseGroup.objects.filter(
            Q(created_by=request.user)
            | Q(memberships__user=request.user)
        ).distinct(),
        pk=pk,
    )

    memberships = group.memberships.select_related("user")

    is_owner = group.created_by_id == request.user.pk

    return render(
        request,
        "expenses/group_detail.html",
        {
            "group": group,
            "memberships": memberships,
            "is_owner": is_owner,
            "member_form": (
                AddGroupMemberForm() if is_owner else None
            ),
        },
    )


@login_required
def group_edit(request, pk):
    group = get_object_or_404(
        ExpenseGroup,
        pk=pk,
        created_by=request.user,
    )

    if request.method == "POST":
        form = ExpenseGroupForm(
            request.POST,
            instance=group,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Expense group updated successfully!",
            )

            return redirect(
                "expenses:group_detail",
                pk=group.pk,
            )

        else:
            messages.error(
                request,
                "Group update failed. Please correct the errors below.",
            )

    else:
        form = ExpenseGroupForm(instance=group)

    return render(
        request,
        "expenses/group_form.html",
        {
            "form": form,
            "page_title": "Edit Expense Group",
            "button_text": "Save Changes",
        },
    )


@login_required
@require_POST
def group_delete(request, pk):
    group = get_object_or_404(
        ExpenseGroup,
        pk=pk,
        created_by=request.user,
    )

    group.delete()

    messages.success(
        request,
        "Expense group deleted successfully!",
    )

    return redirect("expenses:group_list")


@login_required
@require_POST
def group_add_member(request, pk):
    group = get_object_or_404(
        ExpenseGroup,
        pk=pk,
        created_by=request.user,
    )

    form = AddGroupMemberForm(request.POST)

    if form.is_valid():
        username = form.cleaned_data["username"]

        user = User.objects.filter(
            username__iexact=username
        ).first()

        if user is None:
            messages.error(
                request,
                "No user was found with that username.",
            )

        else:
            membership, created = (
                GroupMembership.objects.get_or_create(
                    group=group,
                    user=user,
                )
            )

            if created:
                messages.success(
                    request,
                    f"{user.username} was added to the group!",
                )

            else:
                messages.warning(
                    request,
                    "This user is already a group member.",
                )

    else:
        messages.error(
            request,
            "Unable to add the member. Please enter a valid username.",
        )

    return redirect(
        "expenses:group_detail",
        pk=group.pk,
    )


# ========================================
# ACCESS CONTROL
# ========================================

def accessible_group(user, pk):
    """
    Return a group only if the user created it
    or belongs to it.

    Inaccessible and nonexistent groups return 404.
    """
    return get_object_or_404(
        ExpenseGroup.objects.filter(
            Q(created_by=user)
            | Q(memberships__user=user)
        ).distinct(),
        pk=pk,
    )


# ========================================
# EXPENSE TRACKING AND SPLITTING
# ========================================

@login_required
def expense_list(request, group_pk):
    group = accessible_group(
        request.user,
        group_pk,
    )

    expenses = (
        Expense.objects.filter(group=group)
        .select_related("paid_by", "created_by")
        .prefetch_related("shares__user")
        .order_by("-created_at")
    )

    return render(
        request,
        "expenses/expense_list.html",
        {
            "group": group,
            "expenses": expenses,
        },
    )


@login_required
def expense_create(request, group_pk):
    group = accessible_group(
        request.user,
        group_pk,
    )

    if request.method == "POST":
        form = ExpenseForm(
            request.POST,
            group=group,
        )

        if form.is_valid():
            try:
                with transaction.atomic():
                    expense = form.save(commit=False)
                    expense.group = group
                    expense.created_by = request.user
                    expense.save()

                    split_expense_equally(expense)

            except ValueError as error:
                form.add_error(None, str(error))

                messages.error(
                    request,
                    "Unable to save the expense. Please review the errors below.",
                )

            else:
                messages.success(
                    request,
                    "Expense created and split successfully!",
                )

                return redirect(
                    "expenses:expense_list",
                    group_pk=group.pk,
                )

        else:
            messages.error(
                request,
                "Expense creation failed. Please check the entered details.",
            )

    else:
        form = ExpenseForm(group=group)

    return render(
        request,
        "expenses/expense_form.html",
        {
            "group": group,
            "form": form,
            "page_title": "Add Expense",
            "button_text": "Save Expense",
        },
    )


@login_required
def expense_edit(request, group_pk, pk):
    group = accessible_group(
        request.user,
        group_pk,
    )

    expense = get_object_or_404(
        Expense,
        pk=pk,
        group=group,
        created_by=request.user,
    )

    if request.method == "POST":
        form = ExpenseForm(
            request.POST,
            instance=expense,
            group=group,
        )

        if form.is_valid():
            try:
                with transaction.atomic():
                    expense = form.save()
                    split_expense_equally(expense)

            except ValueError as error:
                form.add_error(None, str(error))

                messages.error(
                    request,
                    "Unable to update the expense. Please review the errors below.",
                )

            else:
                messages.success(
                    request,
                    "Expense updated successfully!",
                )

                return redirect(
                    "expenses:expense_list",
                    group_pk=group.pk,
                )

        else:
            messages.error(
                request,
                "Expense update failed. Please check the entered details.",
            )

    else:
        form = ExpenseForm(
            instance=expense,
            group=group,
        )

    return render(
        request,
        "expenses/expense_form.html",
        {
            "group": group,
            "form": form,
            "page_title": "Edit Expense",
            "button_text": "Save Changes",
        },
    )


@login_required
@require_POST
def expense_delete(request, group_pk, pk):
    group = accessible_group(
        request.user,
        group_pk,
    )

    expense = get_object_or_404(
        Expense,
        pk=pk,
        group=group,
        created_by=request.user,
    )

    expense.delete()

    messages.success(
        request,
        "Expense deleted successfully!",
    )

    return redirect(
        "expenses:expense_list",
        group_pk=group.pk,
    )
