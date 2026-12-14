from django.contrib import admin
from .models import Business, BusinessSettings, Employee, Membership

admin.site.register([Business, BusinessSettings, Employee, Membership])
