from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404

from .models import Transaction, Category, Budget
from .forms import TransactionForm, BudgetForm

def _month_bounds(year: int, month: int):
    first = date(year, month, 1)
    if month == 12:
        last = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    return first, last

@login_required
def dashboard(request):
    # Select month/year (defaults to today)
    y = int(request.GET.get("y", date.today().year))
    m = int(request.GET.get("m", date.today().month))
    start, end = _month_bounds(y, m)

    # Ensure a few starter categories for convenience
    defaults = [("Income", "INCOME"), ("Salary", "INCOME"),
                ("Groceries", "EXPENSE"), ("Rent", "EXPENSE"),
                ("Utilities", "EXPENSE"), ("Dining", "EXPENSE")]
    for n, t in defaults:
        Category.objects.get_or_create(owner=request.user, name=n, type=t)

    tx_qs = (
        Transaction.objects
        .filter(owner=request.user, date__range=(start, end))
        .select_related("category")
    )

    income_total = tx_qs.filter(category__type="INCOME").aggregate(s=Sum("amount"))["s"] or Decimal("0")
    expense_total = tx_qs.filter(category__type="EXPENSE").aggregate(s=Sum("amount"))["s"] or Decimal("0")
    net = income_total - expense_total

    # Pie data: expenses by category
    cat_sums = (
        tx_qs.filter(category__type="EXPENSE")
             .values("category__name")
             .annotate(total=Sum("amount"))
             .order_by("-total")
    )
    pie_labels = [row["category__name"] for row in cat_sums]
    pie_values = [float(row["total"]) for row in cat_sums]

    # Line data: running balance across the month (income - expenses)
    daily_income, daily_expense = defaultdict(Decimal), defaultdict(Decimal)
    for t in tx_qs:
        if t.category.type == "INCOME":
            daily_income[t.date] += t.amount
        else:
            daily_expense[t.date] += t.amount

    running, bal, d = [], Decimal("0"), start
    while d <= end:
        bal += daily_income[d] - daily_expense[d]
        running.append({"date": d.isoformat(), "balance": float(bal)})
        d += timedelta(days=1)

    # Budgets vs. spent
    budgets = Budget.objects.filter(owner=request.user).select_related("category")
    spent_rows = (
        tx_qs.filter(category__type="EXPENSE")
             .values("category_id")
             .annotate(s=Sum("amount"))
    )
    spent_map = {r["category_id"]: r["s"] or Decimal("0") for r in spent_rows}
    budget_rows = []
    for b in budgets:
        spent = float(spent_map.get(b.category_id, Decimal("0")))
        budget_rows.append({"category": b.category.name, "limit": float(b.monthly_limit), "spent": spent})

    context = {
        "year": y, "month": m, "start": start, "end": end,
        "income_total": float(income_total), "expense_total": float(expense_total), "net": float(net),
        "pie_labels": pie_labels, "pie_values": pie_values,
        "running": running,
        "budget_rows": budget_rows,
    }
    return render(request, "ledger/dashboard.html", context)

@login_required
def transaction_list(request):
    q = request.GET.get("q", "").strip()
    ttype = request.GET.get("type", "")
    cat = request.GET.get("cat", "")

    tx = Transaction.objects.filter(owner=request.user).select_related("category")
    if q:
        tx = tx.filter(Q(note__icontains=q) | Q(category__name__icontains=q))
    if ttype in {"INCOME", "EXPENSE"}:
        tx = tx.filter(category__type=ttype)
    if cat:
        tx = tx.filter(category__name__iexact=cat)
    return render(request, "ledger/transaction_list.html", {"tx": tx})

@login_required
def transaction_create(request):
    if request.method == "POST":
        form = TransactionForm(request.POST, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.owner = request.user
            obj.save()
            return redirect("transaction_list")
    else:
        form = TransactionForm(user=request.user)
    return render(request, "ledger/transaction_form.html", {"form": form, "mode": "Create"})

@login_required
def transaction_update(request, pk):
    obj = get_object_or_404(Transaction, pk=pk, owner=request.user)
    if request.method == "POST":
        form = TransactionForm(request.POST, instance=obj, user=request.user)
        if form.is_valid():
            form.save()
            return redirect("transaction_list")
    else:
        form = TransactionForm(instance=obj, user=request.user)
    return render(request, "ledger/transaction_form.html", {"form": form, "mode": "Edit"})

@login_required
def transaction_delete(request, pk):
    obj = get_object_or_404(Transaction, pk=pk, owner=request.user)
    if request.method == "POST":
        obj.delete()
        return redirect("transaction_list")
    return render(request, "ledger/transaction_confirm_delete.html", {"obj": obj})

@login_required
def budget_list(request):
    items = Budget.objects.filter(owner=request.user).select_related("category")
    return render(request, "ledger/budget_list.html", {"items": items})

@login_required
def budget_create(request):
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.owner = request.user
            obj.save()
            return redirect("budget_list")
    else:
        form = BudgetForm(user=request.user)
    return render(request, "ledger/budget_form.html", {"form": form, "mode": "Create"})

@login_required
def budget_update(request, pk):
    obj = get_object_or_404(Budget, pk=pk, owner=request.user)
    if request.method == "POST":
        form = BudgetForm(request.POST, instance=obj, user=request.user)
        if form.is_valid():
            form.save()
            return redirect("budget_list")
    else:
        form = BudgetForm(instance=obj, user=request.user)
    return render(request, "ledger/budget_form.html", {"form": form, "mode": "Edit"})

@login_required
def budget_delete(request, pk):
    obj = get_object_or_404(Budget, pk=pk, owner=request.user)
    if request.method == "POST":
        obj.delete()
        return redirect("budget_list")
    return render(request, "ledger/budget_confirm_delete.html", {"obj": obj})

@login_required
def export_csv(request):
    import csv
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="transactions.csv"'
    writer = csv.writer(resp)
    writer.writerow(["date", "type", "category", "amount", "note"])
    for t in (Transaction.objects
              .filter(owner=request.user)
              .select_related("category")
              .order_by("-date", "-id")):
        writer.writerow([t.date.isoformat(), t.category.type, t.category.name, str(t.amount), t.note])
    return resp
