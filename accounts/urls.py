
from django.urls import path
from accounts import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),

    
    path(
        'my-booking/',
        views.my_booking_view,
        name='my_booking'
    ),

    
    path(
        'booking-history/',
        views.my_bookings_view,
        name='booking_history'
    ),

    
    path(
        'my-bookings/',
        views.my_bookings_view,
        name='my_bookings'
    ),

    path(
        'bookings/<int:booking_id>/cancel/',
        views.cancel_booking_view,
        name='cancel_booking'
    ),

    path(
        'my-tickets/',
        views.my_tickets_view,
        name='my_tickets'
    ),
]
