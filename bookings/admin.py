
from django.contrib import admin

from .models import (
    Booking,
    BookingSeat,
    SeatHold,
    Cancellation,
    Ticket,
)


admin.site.register(Booking)
admin.site.register(BookingSeat)
admin.site.register(SeatHold)
admin.site.register(Cancellation)
admin.site.register(Ticket)
