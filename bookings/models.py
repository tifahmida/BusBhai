
import uuid

from datetime import timedelta

from django.db import models
from django.db.models import Q
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone


def get_hold_expiry():
    return timezone.now() + timedelta(minutes=15)


class Booking(models.Model):

    BOOKING_STATUS = [
        ('PENDING', 'Pending'),
        ('CONFIRMED', 'Confirmed'),
        ('CANCELLED', 'Cancelled'),
        ('EXPIRED', 'Expired'),
    ]

    BOOKING_SOURCE = [
        ('ONLINE', 'Online'),
        ('COUNTER', 'Counter'),
    ]

    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='passenger_bookings'
    )

    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_bookings'
    )

    trip = models.ForeignKey(
        'buses.Trip',
        on_delete=models.PROTECT,
        related_name='bookings'
    )

    passenger_name = models.CharField(max_length=100)

    passenger_phone = models.CharField(max_length=15)

    booking_reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    booking_status = models.CharField(
        max_length=15,
        choices=BOOKING_STATUS,
        default='PENDING'
    )

    booking_source = models.CharField(
        max_length=10,
        choices=BOOKING_SOURCE
    )

    total_fare = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # Deadline for completing an online payment.
    payment_deadline = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.booking_reference)


class BookingSeat(models.Model):

    PASSENGER_GENDER_CHOICES = [
        ('MALE', 'Male'),
        ('FEMALE', 'Female'),
        ('OTHER', 'Other'),
    ]

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name='booked_seats'
    )

    trip = models.ForeignKey(
        'buses.Trip',
        on_delete=models.PROTECT,
        related_name='booked_seats'
    )

    seat = models.ForeignKey(
        'buses.Seat',
        on_delete=models.PROTECT,
        related_name='booking_records'
    )

    passenger_name = models.CharField(
        max_length=100,
        null=True,
        blank=False
    )

    passenger_gender = models.CharField(
        max_length=10,
        choices=PASSENGER_GENDER_CHOICES,
        null=True,
        blank=False
    )

    fare = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['trip', 'seat'],
                condition=Q(is_active=True),
                name='unique_active_seat_per_trip'
            )
        ]

    def __str__(self):
        return (
            f"{self.booking.booking_reference} - "
            f"{self.seat.seat_number} - "
            f"{self.passenger_name}"
        )

    def clean(self):
        super().clean()

        if self.booking_id and self.trip_id:
            if self.booking.trip_id != self.trip_id:
                raise ValidationError(
                    "The seat reservation trip must match the booking trip."
                )

        if self.seat_id and self.trip_id:
            if self.seat.bus_id != self.trip.bus_id:
                raise ValidationError(
                    "The selected seat must belong to the bus assigned to this trip."
                )


class SeatHold(models.Model):

    trip = models.ForeignKey(
        'buses.Trip',
        on_delete=models.PROTECT,
        related_name='seat_holds'
    )

    seat = models.ForeignKey(
        'buses.Seat',
        on_delete=models.PROTECT,
        related_name='seat_holds'
    )

    held_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='seat_holds'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(
        default=get_hold_expiry
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['trip', 'seat'],
                condition=Q(is_active=True),
                name='unique_active_hold_per_trip'
            )
        ]

    def __str__(self):
        return f"{self.trip} - {self.seat.seat_number}"

    def clean(self):
        super().clean()

        if self.seat_id and self.trip_id:
            if self.seat.bus_id != self.trip.bus_id:
                raise ValidationError(
                    "The selected seat must belong to the bus assigned to this trip."
                )

        if self.expires_at and self.expires_at <= timezone.now():
            raise ValidationError(
                "The seat hold expiration must be in the future."
            )


class Cancellation(models.Model):

    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name='cancellation'
    )

    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cancellations'
    )

    reason = models.TextField(blank=True)

    cancelled_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cancellation - {self.booking.booking_reference}"




class Ticket(models.Model):

    TICKET_STATUS = [
        ('ISSUED', 'Issued'),
        ('USED', 'Used'),
        ('CANCELLED', 'Cancelled'),
    ]

    booking_seat = models.OneToOneField(
        BookingSeat,
        on_delete=models.PROTECT,
        related_name='ticket'
    )

    ticket_number = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    qr_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    ticket_status = models.CharField(
        max_length=15,
        choices=TICKET_STATUS,
        default='ISSUED'
    )

    issued_at = models.DateTimeField(auto_now_add=True)

    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_tickets'
    )

    def __str__(self):
        return str(self.ticket_number)

