from django.conf import settings
from django.db import models

class Category(models.Model):
    TYPE_CHOICES = [("INCOME", "Income"), ("EXPENSE", "Expense")]
    name = models.CharField(max_length=80)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="EXPENSE")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="categories")

    class Meta:
        unique_together = ("name", "owner", "type")
        ordering = ["type", "name"]

    def __str__(self):
        return f"{self.name} ({self.type})"

class Transaction(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="transactions")
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # positive numbers
    date = models.DateField()
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.date} {self.category.name} {self.amount}"

class Budget(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, limit_choices_to={"type": "EXPENSE"})
    monthly_limit = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ("owner", "category")

    def __str__(self):
        return f"{self.category.name}: {self.monthly_limit}"
