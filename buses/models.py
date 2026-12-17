
from django.db import models


class Bus(models.Model):

    BUS_TYPES = [
        ('AC', 'AC'),
        ('NON_AC', 'Non-AC'),
    ]

    bus_name = models.CharField(max_length=100)

    bus_number = models.CharField(
        max_length=30,
        unique=True
    )

    bus_type = models.CharField(
        max_length=10,
        choices=BUS_TYPES
    )

    total_seats = models.PositiveIntegerField()

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.bus_name} - {self.bus_number}"


    
class Route(models.Model):

    starting_point = models.CharField(max_length=100)

    destination = models.CharField(max_length=100)

    distance_km = models.PositiveIntegerField()

    estimated_duration = models.DurationField()

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.starting_point} to {self.destination}"




    
class Trip(models.Model):

    TRIP_STATUS = [
        ('SCHEDULED', 'Scheduled'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    bus = models.ForeignKey(
        Bus,
        on_delete=models.PROTECT,
        related_name='trips'
    )

    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name='trips'
    )

    departure_time = models.DateTimeField()

    arrival_time = models.DateTimeField()

    fare = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=15,
        choices=TRIP_STATUS,
        default='SCHEDULED'
    )

    def __str__(self):
        return f"{self.bus} - {self.route} - {self.departure_time}"






class Seat(models.Model):

    SEAT_TYPES = [
        ('WINDOW', 'Window'),
        ('AISLE', 'Aisle'),
        ('OTHER', 'Other'),
    ]

    bus = models.ForeignKey(
        Bus,
        on_delete=models.CASCADE,
        related_name='seats'
    )

    seat_number = models.CharField(max_length=10)

    seat_type = models.CharField(
        max_length=10,
        choices=SEAT_TYPES,
        default='OTHER'
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['bus', 'seat_number'],
                name='unique_seat_per_bus'
            )
        ]

    def __str__(self):
        return f"{self.bus.bus_number} - {self.seat_number}"


