
from django.urls import path
from payments import views

app_name = 'payments'

urlpatterns = [
    path(
        'booking/<int:booking_id>/',
        views.select_payment,
        name='select_payment'
    ),

    path(
        'counter/<int:booking_id>/cash/',
        views.record_counter_cash_payment,
        name='counter_cash_payment'
    ),
]
