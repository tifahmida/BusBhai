
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from bookings.models import Booking, Ticket
from payments.models import Payment



ONLINE_PAYMENT_METHODS = [
    ('BKASH', 'bKash'),
    ('NAGAD', 'Nagad'),
    ('ROCKET', 'Rocket'),
    ('CARD', 'Debit/Credit Card'),
]




def show_successful_payment(request, booking, payment):
    """Display successful payment and generated e-tickets."""

    tickets = Ticket.objects.filter(
        booking_seat__booking=booking
    ).select_related(
        'booking_seat__seat',
        'booking_seat__trip',
    ).order_by(
        'booking_seat__seat__seat_number'
    )

    return render(
        request,
        'payments/payment_result.html',
        {
            'booking': booking,
            'payment': payment,
            'success': True,
            'tickets': tickets,
        }
    )




def generate_booking_tickets(booking):
    """
    Generate one ticket for every active booked seat.

    get_or_create prevents duplicate tickets if payment
    confirmation is repeated.
    """

    active_seats = booking.booked_seats.filter(
        is_active=True
    )

    for booked_seat in active_seats:
        Ticket.objects.get_or_create(
            booking_seat=booked_seat
        )




@login_required
def select_payment(request, booking_id):
    """
    Simulated online payment for passenger bookings.

    Supported methods:
    bKash, Nagad, Rocket and Card.

    Cash is excluded because counter staff record
    cash payments separately.
    """

    booking = get_object_or_404(
        Booking.objects.select_related(
            'trip__bus',
            'trip__route',
        ),
        id=booking_id,
        passenger=request.user,
        booking_source='ONLINE',
    )

    

    if booking.booking_status == 'CONFIRMED':

        payment = booking.payments.filter(
            payment_status='SUCCESS'
        ).order_by('-created_at').first()

        if payment:
            return show_successful_payment(
                request,
                booking,
                payment
            )

        messages.error(
            request,
            'The booking is confirmed, but its successful payment '
            'record could not be found. Please contact the administrator.'
        )

        return redirect('accounts:booking_history')

   

    if request.method == 'POST':

        payment_method = request.POST.get(
            'payment_method',
            ''
        )

        outcome = request.POST.get(
            'outcome',
            ''
        )

        allowed_methods = [
            method for method, label in ONLINE_PAYMENT_METHODS
        ]

        if payment_method not in allowed_methods:

            messages.error(
                request,
                'Please select a valid online payment method.'
            )

            return redirect(
                'payments:select_payment',
                booking_id=booking.id
            )

        if outcome not in ('SUCCESS', 'FAILED'):

            messages.error(
                request,
                'Invalid payment request.'
            )

            return redirect(
                'payments:select_payment',
                booking_id=booking.id
            )

    
    payment = None
    payment_success = False
    expired = False
    error_message = None

    with transaction.atomic():

        locked_booking = (
            Booking.objects
            .select_for_update()
            .get(
                id=booking.id,
                passenger=request.user,
                booking_source='ONLINE',
            )
        )

        if locked_booking.booking_status == 'CONFIRMED':

            payment = locked_booking.payments.filter(
                payment_status='SUCCESS'
            ).order_by('-created_at').first()

            if payment:
                payment_success = True
            else:
                error_message = (
                    'The booking is confirmed but no successful '
                    'payment record was found.'
                )

        elif locked_booking.booking_status != 'PENDING':

            error_message = (
                'This booking is no longer available for payment.'
            )

        elif (
            not locked_booking.payment_deadline
            or locked_booking.payment_deadline <= timezone.now()
        ):

            locked_booking.booking_status = 'EXPIRED'

            locked_booking.save(
                update_fields=['booking_status']
            )

            locked_booking.booked_seats.filter(
                is_active=True
            ).update(
                is_active=False
            )

            expired = True

        else:

            existing_payment = locked_booking.payments.filter(
                payment_status='SUCCESS'
            ).order_by('-created_at').first()

            if existing_payment:

                payment = existing_payment

                locked_booking.booking_status = 'CONFIRMED'

                locked_booking.save(
                    update_fields=['booking_status']
                )

                generate_booking_tickets(locked_booking)

                payment_success = True

            elif request.method == 'POST':

                active_seats = locked_booking.booked_seats.filter(
                    is_active=True
                )

                if not active_seats.exists():

                    error_message = (
                        'No active booked seats were found. '
                        'Please contact the administrator.'
                    )

                else:

                    transaction_id = (
                        'BB-'
                        + uuid.uuid4().hex[:12].upper()
                    )

                    gateway_reference = (
                        'SIM-'
                        + uuid.uuid4().hex[:12].upper()
                    )

                    if outcome == 'SUCCESS':

                        payment = Payment.objects.create(
                            booking=locked_booking,
                            payment_method=payment_method,
                            payment_status='SUCCESS',
                            amount=locked_booking.total_fare,
                            transaction_id=transaction_id,
                            gateway_reference=gateway_reference,
                            paid_at=timezone.now(),
                        )

                        locked_booking.booking_status = 'CONFIRMED'

                        locked_booking.save(
                            update_fields=['booking_status']
                        )

                        generate_booking_tickets(locked_booking)

                        payment_success = True

                    else:

                        payment = Payment.objects.create(
                            booking=locked_booking,
                            payment_method=payment_method,
                            payment_status='FAILED',
                            amount=locked_booking.total_fare,
                            transaction_id=transaction_id,
                            gateway_reference=gateway_reference,
                        )

   

    if expired:

        messages.error(
            request,
            'Your payment deadline has expired. '
            'Your booking is no longer available.'
        )

        return redirect('accounts:booking_history')

    if error_message:

        messages.error(
            request,
            error_message
        )

        return redirect('accounts:booking_history')

    booking.refresh_from_db()

    if payment_success:

        return show_successful_payment(
            request,
            booking,
            payment
        )

    if request.method == 'POST':

        return render(
            request,
            'payments/payment_result.html',
            {
                'booking': booking,
                'payment': payment,
                'success': False,
                'tickets': [],
            }
        )

    
    booked_seats = booking.booked_seats.filter(
        is_active=True
    ).select_related(
        'seat'
    ).order_by(
        'seat__seat_number'
    )

    return render(
        request,
        'payments/payment_checkout.html',
        {
            'booking': booking,
            'booked_seats': booked_seats,
            'payment_methods': ONLINE_PAYMENT_METHODS,
        }
    )




@login_required
def record_counter_cash_payment(request, booking_id):
    """
    Record cash collected by authorized counter staff.

    Only ADMIN and COUNTER_STAFF accounts can access this view.

    Successful cash collection confirms the counter booking
    and generates individual e-tickets.
    """

    if request.method != 'POST':

        messages.error(
            request,
            'Cash payment must be submitted through the counter booking process.'
        )

        return redirect('accounts:dashboard')

    profile = getattr(
        request.user,
        'userprofile',
        None
    )

    allowed_roles = (
        'ADMIN',
        'COUNTER_STAFF',
    )

    if not (
        request.user.is_superuser
        or getattr(profile, 'role', None) in allowed_roles
    ):

        messages.error(
            request,
            'You are not authorized to record counter payments.'
        )

        return redirect('accounts:dashboard')

    payment = None
    error_message = None
    booking = None

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update().select_related(
                'trip__bus',
                'trip__route',
            ),
            id=booking_id,
            booking_source='COUNTER',
        )

        
        if (
            not request.user.is_superuser
            and booking.booked_by_id != request.user.id
            and getattr(profile, 'role', None) != 'ADMIN'
        ):

            error_message = (
                'You are not authorized to process this counter booking.'
            )

        elif booking.booking_status == 'CONFIRMED':

            payment = booking.payments.filter(
                payment_status='SUCCESS',
                payment_method='CASH'
            ).order_by('-created_at').first()

            if payment is None:

                error_message = (
                    'This booking is already confirmed, but no successful '
                    'cash payment record was found.'
                )

            else:

                generate_booking_tickets(booking)

        elif booking.booking_status != 'PENDING':

            error_message = (
                'This counter booking is no longer available.'
            )

        else:

            active_seats = booking.booked_seats.filter(
                is_active=True
            )

            if not active_seats.exists():

                error_message = (
                    'No active booked seats were found for this booking.'
                )

            else:

                existing_success = booking.payments.filter(
                    payment_status='SUCCESS'
                ).exists()

                if existing_success:

                    error_message = (
                        'A successful payment has already been recorded '
                        'for this booking.'
                    )

                else:

                    transaction_id = (
                        'CASH-'
                        + uuid.uuid4().hex[:12].upper()
                    )

                    payment = Payment.objects.create(
                        booking=booking,
                        payment_method='CASH',
                        payment_status='SUCCESS',
                        amount=booking.total_fare,
                        transaction_id=transaction_id,
                        gateway_reference='COUNTER-CASH',
                        recorded_by=request.user,
                        paid_at=timezone.now(),
                    )

                    booking.booking_status = 'CONFIRMED'

                    booking.save(
                        update_fields=['booking_status']
                    )

                    generate_booking_tickets(booking)

    if error_message:

        messages.error(
            request,
            error_message
        )

        return redirect('accounts:dashboard')

    messages.success(
        request,
        'Cash payment recorded successfully. '
        'The counter booking is confirmed and tickets have been generated.'
    )

    booking.refresh_from_db()

    return show_successful_payment(
        request,
        booking,
        payment
    )
