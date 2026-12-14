from django.contrib import admin
from .models import Payment, PaymentAllocation

admin.site.register([Payment, PaymentAllocation])
