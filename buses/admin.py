
from django.contrib import admin
from .models import Bus, Route, Trip, Seat


admin.site.register(Bus)
admin.site.register(Route)
admin.site.register(Trip)
admin.site.register(Seat)
