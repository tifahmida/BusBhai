
from django.urls import path
from bookings import views

app_name = 'bookings'

urlpatterns = [
    path(
        'trip/<int:trip_id>/seats/',
        views.select_seats,
        name='select_seats'
    ),

    path(
        'trip/<int:trip_id>/passengers/',
        views.passenger_details,
        name='passenger_details'
    ),

    path(
        'trip/<int:trip_id>/create/',
        views.create_booking,
        name='create_booking'
    ),

    path(
        'tickets/<uuid:ticket_number>/download/',
        views.download_ticket,
        name='download_ticket'
    ),

    path(
    'tickets/verify/',
    views.verify_ticket,
    name='verify_ticket'
    ),
]
