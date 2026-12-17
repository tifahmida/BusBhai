
from django.urls import path
from bookings import views

app_name = 'bookings'

urlpatterns = [
    path(
        'tickets/<uuid:ticket_number>/download/',
        views.download_ticket,
        name='download_ticket'
    ),
]
