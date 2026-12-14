from django.contrib import admin
from .models import Expense, ExpenseCategory, Receipt

admin.site.register([Expense, ExpenseCategory, Receipt])
