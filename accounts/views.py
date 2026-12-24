
import base64
from io import BytesIO

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import UserProfile
from bookings.models import Booking, BookingSeat, Cancellation, Ticket
from bookings.utils.qr_generator import generate_ticket_qr



def register_view(request):

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not all([username, email, password, confirm_password]):
            messages.error(request, 'Please complete all required fields.')

        elif password != confirm_password:
            messages.error(request, 'Passwords do not match.')

        elif User.objects.filter(username=username).exists():
            messages.error(request, 'This username is already taken.')

        elif User.objects.filter(email=email).exists():
            messages.error(request, 'This email is already registered.')

        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            UserProfile.objects.create(
                user=user,
                phone=phone,
                role='PASSENGER'
            )

            messages.success(
                request,
                'Registration successful. Please log in.'
            )

            return redirect('accounts:login')

    return render(request, 'accounts/register.html')




def login_view(request):

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            login(request, user)

            return redirect('accounts:dashboard')

        messages.error(request, 'Invalid username or password.')

    return render(request, 'accounts/login.html')



@login_required
@require_POST
def logout_view(request):

    logout(request)

    messages.success(request, 'You have logged out successfully.')

    return redirect('accounts:login')



@login_required
def dashboard_view(request):

    return render(request, 'accounts/dashboard.html')




@login_required
def my_booking_view(request):

    return render(request, 'accounts/my_booking.html')




def expire_passenger_bookings(user):

    now = timezone.now()

    expired_bookings = Booking.objects.filter(
        passenger=user,
        booking_source='ONLINE',
        booking_status='PENDING',
        payment_deadline__isnull=False,
        payment_deadline__lte=now
    )

    for booking in expired_bookings:

        with transaction.atomic():

            locked_booking = Booking.objects.select_for_update().filter(
                pk=booking.pk,
                booking_status='PENDING',
                payment_deadline__lte=now
            ).first()

            if locked_booking is None:
                continue

            locked_booking.booking_status = 'EXPIRED'
            locked_booking.save(update_fields=['booking_status'])

            BookingSeat.objects.filter(
                booking=locked_booking,
                is_active=True
            ).update(is_active=False)



@login_required
def my_bookings_view(request):

    expire_passenger_bookings(request.user)

    bookings = Booking.objects.filter(
        passenger=request.user
    )

    total_bookings = bookings.count()

    confirmed_bookings = bookings.filter(
        booking_status='CONFIRMED'
    ).count()

    pending_bookings = bookings.filter(
        booking_status='PENDING'
    ).count()

    search_query = request.GET.get('search', '').strip()
    selected_status = request.GET.get('status', '').strip().upper()

    if search_query:

        bookings = bookings.filter(
            Q(booking_reference__icontains=search_query)
        )

    allowed_statuses = [
        'PENDING',
        'CONFIRMED',
        'CANCELLED',
        'EXPIRED'
    ]

    if selected_status in allowed_statuses:

        bookings = bookings.filter(
            booking_status=selected_status
        )

    bookings = bookings.select_related(
        'trip',
        'trip__bus',
        'trip__route'
    ).prefetch_related(
        'booked_seats',
        'booked_seats__seat',
        'booked_seats__ticket',
        'payments'
    ).order_by('-created_at')

    context = {
        'bookings': bookings,
        'total_bookings': total_bookings,
        'confirmed_bookings': confirmed_bookings,
        'pending_bookings': pending_bookings,
        'search_query': search_query,
        'selected_status': selected_status,
    }

    return render(
        request,
        'accounts/booking_history.html',
        context
    )




@login_required
@require_POST
def cancel_booking_view(request, booking_id):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            id=booking_id,
            passenger=request.user
        )

        if booking.booking_status in ['CANCELLED', 'EXPIRED']:

            messages.error(
                request,
                'This booking cannot be cancelled again.'
            )

            return redirect('accounts:my_bookings')

        if booking.booking_status == 'PENDING':

            if (
                booking.payment_deadline
                and booking.payment_deadline <= timezone.now()
            ):

                booking.booking_status = 'EXPIRED'
                booking.save(update_fields=['booking_status'])

                BookingSeat.objects.filter(
                    booking=booking,
                    is_active=True
                ).update(is_active=False)

                messages.error(
                    request,
                    'The payment deadline has passed. Your booking has expired.'
                )

                return redirect('accounts:my_bookings')

        reason = request.POST.get('reason', '').strip()

        booking.booking_status = 'CANCELLED'
        booking.save(update_fields=['booking_status'])

        BookingSeat.objects.filter(
            booking=booking,
            is_active=True
        ).update(is_active=False)

        Ticket.objects.filter(
            booking_seat__booking=booking,
            ticket_status='ISSUED'
        ).update(ticket_status='CANCELLED')

        Cancellation.objects.get_or_create(
            booking=booking,
            defaults={
                'cancelled_by': request.user,
                'reason': reason,
            }
        )

    messages.success(
        request,
        'Your booking has been cancelled successfully.'
    )

    return redirect('accounts:my_bookings')



@login_required
def my_tickets_view(request):

    tickets = Ticket.objects.filter(
        booking_seat__booking__passenger=request.user
    ).select_related(
        'booking_seat',
        'booking_seat__booking',
        'booking_seat__trip',
        'booking_seat__seat',
        'booking_seat__booking__trip__bus',
        'booking_seat__booking__trip__route'
    ).order_by('-issued_at')

    for ticket in tickets:

        qr_image = generate_ticket_qr(ticket.qr_token)

        if isinstance(qr_image, BytesIO):
            qr_bytes = qr_image.getvalue()

        elif hasattr(qr_image, 'read'):
            qr_image.seek(0)
            qr_bytes = qr_image.read()

        else:
            qr_bytes = qr_image

        ticket.qr_code_base64 = base64.b64encode(
            qr_bytes
        ).decode('utf-8')

    context = {
        'tickets': tickets,
    }

    return render(
        request,
        'accounts/my_tickets.html',
        context
    )
