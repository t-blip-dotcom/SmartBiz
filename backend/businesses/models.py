from datetime import time

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models


def default_days():
    return [0, 1, 2, 3, 4, 5]          # Monday..Saturday (Monday = 0)


def default_methods():
    return ["cash", "mpesa"]


class Business(models.Model):
    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)          # public booking link: /book/<slug>
    description = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to="logos/", blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class BusinessSettings(models.Model):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name="settings")
    opening_time = models.TimeField(default=time(8, 0))
    closing_time = models.TimeField(default=time(18, 0))
    working_days = ArrayField(models.SmallIntegerField(), default=default_days)
    slot_minutes = models.PositiveSmallIntegerField(default=30)
    min_notice_minutes = models.PositiveIntegerField(default=60)
    hold_minutes = models.PositiveSmallIntegerField(default=15)       # how long an unpaid online slot is held
    cancellation_notice_hours = models.PositiveIntegerField(default=24)
    early_cancel_refund_percent = models.PositiveSmallIntegerField(default=100)  # cancelled with enough notice
    late_cancel_refund_percent = models.PositiveSmallIntegerField(default=0)     # cancelled too late
    no_show_refund_percent = models.PositiveSmallIntegerField(default=0)
    payment_methods = ArrayField(models.CharField(max_length=30), default=default_methods)
    mpesa_till = models.CharField(max_length=60, blank=True)          # shown to clients when paying the fee
    payment_instructions = models.TextField(blank=True)
    allow_multiple_services = models.BooleanField(default=True)
    admin_can_confirm_unpaid = models.BooleanField(default=True)      # staff may confirm without the fee
    debt_due_days = models.PositiveSmallIntegerField(default=14)


class Membership(models.Model):
    ROLES = [("owner", "Owner"), ("manager", "Manager"), ("employee", "Employee")]
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=ROLES)
    permissions = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "user"], name="uniq_membership")]


class Employee(models.Model):
    """A person who performs services. Has a login only if `user` is set."""
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="employees")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="employee_profile")
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
