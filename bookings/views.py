import re
import uuid

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingSeat,
    SeatHold,
    Ticket,
)

from buses.models import Trip, Seat

from bookings.utils.pdf_generator import generate_ticket_pdf





HOLD_DURATION_MINUTES = 15




def get_bookable_trip(trip_id):
    """Return a scheduled trip that has not departed."""

    return get_object_or_404(
        Trip.objects.select_related('bus', 'route'),
        id=trip_id,
        status='SCHEDULED',
        bus__is_active=True,
        route__is_active=True,
        departure_time__gt=timezone.now()
    )



def expire_pending_bookings(trip=None):
    """
    Expire pending online bookings after their payment deadline.

    Their active BookingSeat records are also released.
    """

    now = timezone.now()

    expired_bookings = Booking.objects.filter(
        booking_status='PENDING',
        booking_source='ONLINE'
    ).filter(
        Q(payment_deadline__isnull=True)
        | Q(payment_deadline__lte=now)
    )

    if trip is not None:
        expired_bookings = expired_bookings.filter(trip=trip)

    with transaction.atomic():

        booking_ids = list(
            expired_bookings.select_for_update().values_list(
                'id',
                flat=True
            )
        )

        if booking_ids:

            Booking.objects.filter(
                id__in=booking_ids,
                booking_status='PENDING'
            ).update(booking_status='EXPIRED')

            BookingSeat.objects.filter(
                booking_id__in=booking_ids,
                is_active=True
            ).update(is_active=False)




def release_expired_holds(trip):
    """Deactivate expired holds and expire unpaid bookings."""

    expire_pending_bookings(trip)

    SeatHold.objects.filter(
        trip=trip,
        is_active=True,
        expires_at__lte=timezone.now()
    ).update(is_active=False)




@login_required
def select_seats(request, trip_id):

    trip = get_bookable_trip(trip_id)

    release_expired_holds(trip)

    if request.method == 'POST':

        try:

            selected_seat_ids = list(
                dict.fromkeys(
                    int(seat_id)
                    for seat_id in request.POST.getlist('seat_ids')
                )
            )

            if not selected_seat_ids:
                raise ValueError('Please select at least one seat.')

            with transaction.atomic():

                selected_seats = list(
                    Seat.objects.select_for_update().filter(
                        id__in=selected_seat_ids,
                        bus=trip.bus,
                        is_active=True
                    ).order_by('id')
                )

                if len(selected_seats) != len(selected_seat_ids):
                    raise ValueError(
                        'One or more selected seats are invalid.'
                    )

                now = timezone.now()

               

                if BookingSeat.objects.filter(
                    trip=trip,
                    seat_id__in=selected_seat_ids,
                    is_active=True
                ).exists():

                    raise ValueError(
                        'One or more selected seats have already been booked.'
                    )

                

                if SeatHold.objects.filter(
                    trip=trip,
                    seat_id__in=selected_seat_ids,
                    is_active=True,
                    expires_at__gt=now
                ).exclude(
                    held_by=request.user
                ).exists():

                    raise ValueError(
                        'One or more selected seats are currently held '
                        'by another passenger.'
                    )

                

                old_hold = SeatHold.objects.filter(
                    trip=trip,
                    held_by=request.user,
                    is_active=True,
                    expires_at__gt=now
                ).order_by('expires_at').first()

                if old_hold:
                    expiry_time = old_hold.expires_at
                else:
                    expiry_time = now + timedelta(
                        minutes=HOLD_DURATION_MINUTES
                    )

                
                SeatHold.objects.filter(
                    trip=trip,
                    held_by=request.user,
                    is_active=True
                ).exclude(
                    seat_id__in=selected_seat_ids
                ).update(is_active=False)

                

                for seat in selected_seats:

                    existing_hold = SeatHold.objects.filter(
                        trip=trip,
                        seat=seat,
                        held_by=request.user,
                        is_active=True
                    ).first()

                    if existing_hold:

                        existing_hold.expires_at = expiry_time
                        existing_hold.save(update_fields=['expires_at'])

                    else:

                        SeatHold.objects.create(
                            trip=trip,
                            seat=seat,
                            held_by=request.user,
                            expires_at=expiry_time,
                            is_active=True
                        )

            messages.success(
                request,
                'Your seats are held. Complete your details and payment '
                'before the time shown.'
            )

            return redirect(
                'bookings:passenger_details',
                trip_id=trip.id
            )

        except ValueError as error:

            messages.error(request, str(error))

        except IntegrityError:

            messages.error(
                request,
                'A seat was just selected by another passenger. '
                'Please refresh and select available seats again.'
            )

    

    seats = list(
        trip.bus.seats.filter(is_active=True).order_by('seat_number')
    )

    booked_seat_records = BookingSeat.objects.filter(
        trip=trip,
        is_active=True
    ).values('seat_id', 'passenger_gender')

    booked_gender_by_seat = {
        record['seat_id']: record['passenger_gender']
        for record in booked_seat_records
    }

    booked_seat_ids = set(booked_gender_by_seat.keys())

    
    held_seat_ids = set(
        SeatHold.objects.filter(
            trip=trip,
            is_active=True,
            expires_at__gt=timezone.now()
        ).exclude(
            held_by=request.user
        ).values_list('seat_id', flat=True)
    )

    for seat in seats:

        seat.booked_gender = ''

        if seat.id in booked_seat_ids:

            seat.availability = 'BOOKED'
            seat.booked_gender = booked_gender_by_seat.get(seat.id, '')

        elif seat.id in held_seat_ids:

            seat.availability = 'HELD'

        else:

            seat.availability = 'AVAILABLE'

    return render(
        request,
        'bookings/seat_selection.html',
        {
            'trip': trip,
            'seats': seats,
        }
    )




@login_required
def passenger_details(request, trip_id):

    trip = get_bookable_trip(trip_id)

    release_expired_holds(trip)

    session_key = f'passenger_details_{trip.id}'

   

    holds = list(
        SeatHold.objects.filter(
            trip=trip,
            held_by=request.user,
            is_active=True,
            expires_at__gt=timezone.now()
        ).select_related('seat').order_by('seat__seat_number')
    )

    if not holds:

        request.session.pop(session_key, None)

        messages.error(
            request,
            'Your seat hold has expired. Please select your seats again.'
        )

        return redirect('bookings:select_seats', trip_id=trip.id)

    held_ids = {hold.seat_id for hold in holds}

    

    if BookingSeat.objects.filter(
        trip=trip,
        seat_id__in=held_ids,
        is_active=True
    ).exists():

        messages.error(
            request,
            'A selected seat is already booked. Please select seats again.'
        )

        return redirect('bookings:select_seats', trip_id=trip.id)

    
    saved_details = request.session.get(session_key, {})

    profile = getattr(request.user, 'userprofile', None)

    contact_name = (
        saved_details.get('contact_name')
        or request.user.get_full_name()
        or request.user.username
    )

    contact_phone = (
        saved_details.get('contact_phone')
        or getattr(profile, 'phone', '')
        or ''
    )

    passenger_values = {
        passenger['seat_id']: passenger
        for passenger in saved_details.get('passengers', [])
    }

    if request.method == 'POST':

        submitted_seat_ids = set(request.POST.getlist('seat_ids'))

        expected_seat_ids = {str(seat_id) for seat_id in held_ids}

        if submitted_seat_ids != expected_seat_ids:

            messages.error(
                request,
                'Your held seats changed or expired. Please select again.'
            )

            return redirect('bookings:select_seats', trip_id=trip.id)

        contact_name = request.POST.get('contact_name', '').strip()
        contact_phone = request.POST.get('contact_phone', '').strip()

        clean_phone = re.sub(r'[\s-]', '', contact_phone)

        errors = []
        passengers = []

       
        if not contact_name:

            errors.append('Please enter the booking contact name.')

        elif len(contact_name) > 100:

            errors.append('Contact name must be 100 characters or fewer.')

        if not re.fullmatch(r'\+?[0-9]{10,14}', clean_phone):

            errors.append(
                'Please enter a valid phone number, such as 01712345678.'
            )

       

        for hold in holds:

            name = request.POST.get(
                f'passenger_name_{hold.seat_id}',
                ''
            ).strip()

            gender = request.POST.get(
                f'passenger_gender_{hold.seat_id}',
                ''
            )

            if not name:

                errors.append(
                    f'Please enter the passenger name for seat '
                    f'{hold.seat.seat_number}.'
                )

            elif len(name) > 100:

                errors.append(
                    f'Name for seat {hold.seat.seat_number} is too long.'
                )

            if gender not in ('MALE', 'FEMALE', 'OTHER'):

                errors.append(
                    f'Please select a gender for seat '
                    f'{hold.seat.seat_number}.'
                )

            passengers.append({
                'seat_id': hold.seat_id,
                'seat_number': str(hold.seat.seat_number),
                'passenger_name': name,
                'passenger_gender': gender,
            })

        passenger_values = {
            passenger['seat_id']: passenger
            for passenger in passengers
        }

        if errors:

            for error in errors:
                messages.error(request, error)

        else:

            
            request.session[session_key] = {
                'contact_name': contact_name,
                'contact_phone': clean_phone,
                'passengers': passengers,
            }

            request.session.modified = True

           
            return create_booking(request, trip_id=trip.id)

   

    for hold in holds:

        data = passenger_values.get(hold.seat_id, {})

        hold.saved_passenger_name = data.get('passenger_name', '')
        hold.saved_passenger_gender = data.get('passenger_gender', '')

    return render(
        request,
        'bookings/passenger_details.html',
        {
            'trip': trip,
            'holds': holds,
            'contact_name': contact_name,
            'contact_phone': contact_phone,
            'total_fare': trip.fare * len(holds),
            'hold_expires_at': min(hold.expires_at for hold in holds),
        }
    )




@login_required
def create_booking(request, trip_id):
    """Create a pending booking from validated passenger details."""

    if request.method != 'POST':

        return redirect('bookings:passenger_details', trip_id=trip_id)

    trip = get_bookable_trip(trip_id)

    release_expired_holds(trip)

    session_key = f'passenger_details_{trip.id}'

    saved_details = request.session.get(session_key)

    if not saved_details:

        messages.error(
            request,
            'Please enter passenger details before continuing.'
        )

        return redirect('bookings:passenger_details', trip_id=trip.id)

    passengers = saved_details.get('passengers', [])

    if not passengers:

        messages.error(request, 'Passenger information is missing.')

        return redirect('bookings:passenger_details', trip_id=trip.id)

    try:

        with transaction.atomic():

            now = timezone.now()

            holds = list(
                SeatHold.objects.select_for_update().filter(
                    trip=trip,
                    held_by=request.user,
                    is_active=True,
                    expires_at__gt=now
                ).select_related('seat').order_by('seat_id')
            )

            held_ids = {hold.seat_id for hold in holds}

            passenger_ids = {
                passenger.get('seat_id')
                for passenger in passengers
            }

            if not holds or held_ids != passenger_ids:

                raise ValueError(
                    'Your seat hold has expired or changed. '
                    'Please select your seats again.'
                )

            seat_ids = sorted(held_ids)

            locked_seats = list(
                Seat.objects.select_for_update().filter(
                    id__in=seat_ids,
                    bus=trip.bus,
                    is_active=True
                ).order_by('id')
            )

            if len(locked_seats) != len(seat_ids):

                raise ValueError(
                    'One or more selected seats are no longer available.'
                )

            if BookingSeat.objects.filter(
                trip=trip,
                seat_id__in=seat_ids,
                is_active=True
            ).exists():

                raise ValueError(
                    'One or more selected seats have already been booked.'
                )

            contact_name = saved_details.get('contact_name', '').strip()
            contact_phone = saved_details.get('contact_phone', '').strip()

            if (
                not contact_name
                or len(contact_name) > 100
                or not re.fullmatch(r'\+?[0-9]{10,14}', contact_phone)
            ):

                raise ValueError(
                    'Booking contact information is invalid. '
                    'Please enter it again.'
                )

            passenger_by_seat = {
                passenger['seat_id']: passenger
                for passenger in passengers
            }

            for seat_id in seat_ids:

                passenger = passenger_by_seat.get(seat_id)

                if (
                    not passenger
                    or not passenger.get('passenger_name')
                    or len(passenger['passenger_name']) > 100
                    or passenger.get('passenger_gender')
                    not in ('MALE', 'FEMALE', 'OTHER')
                ):

                    raise ValueError(
                        'Passenger information is incomplete or invalid.'
                    )

            total_fare = trip.fare * len(holds)

            booking = Booking.objects.create(
                passenger=request.user,
                booked_by=request.user,
                trip=trip,
                passenger_name=contact_name,
                passenger_phone=contact_phone,
                booking_status='PENDING',
                booking_source='ONLINE',
                total_fare=total_fare,
                payment_deadline=min(hold.expires_at for hold in holds)
            )

            BookingSeat.objects.bulk_create([
                BookingSeat(
                    booking=booking,
                    trip=trip,
                    seat=hold.seat,
                    passenger_name=passenger_by_seat[
                        hold.seat_id
                    ]['passenger_name'],
                    passenger_gender=passenger_by_seat[
                        hold.seat_id
                    ]['passenger_gender'],
                    fare=trip.fare,
                    is_active=True
                )
                for hold in holds
            ])

           

            SeatHold.objects.filter(
                id__in=[hold.id for hold in holds]
            ).update(is_active=False)

        
        request.session.pop(session_key, None)
        request.session.modified = True

        messages.success(
            request,
            'Your booking has been created. '
            'Complete payment before the deadline shown.'
        )

        return redirect('payments:select_payment', booking_id=booking.id)

    except ValueError as error:

        messages.error(request, str(error))

    except IntegrityError:

        messages.error(
            request,
            'One or more seats were just booked by another passenger. '
            'Please select seats again.'
        )

    return redirect('bookings:passenger_details', trip_id=trip.id)




@login_required
def download_ticket(request, ticket_number):

    ticket = get_object_or_404(
        Ticket.objects.select_related(
            'booking_seat__booking',
            'booking_seat__trip__bus',
            'booking_seat__trip__route',
            'booking_seat__seat',
        ),
        ticket_number=ticket_number,
        booking_seat__booking__passenger=request.user,
    )

    booking = ticket.booking_seat.booking

    if booking.booking_status != 'CONFIRMED':
        raise Http404('Ticket is not available.')

    successful_payment = booking.payments.filter(
        payment_status='SUCCESS'
    ).exists()

    if not successful_payment:
        raise Http404('Payment has not been completed.')

    if ticket.ticket_status == 'CANCELLED':
        raise Http404('This ticket has been cancelled.')

    pdf_buffer = generate_ticket_pdf(ticket)

    return FileResponse(
        pdf_buffer,
        as_attachment=True,
        filename=f'BusBhai_Ticket_{ticket.ticket_number}.pdf',
        content_type='application/pdf'
    )




@login_required
def verify_ticket(request):

    profile = getattr(request.user, 'userprofile', None)

    allowed_roles = ('ADMIN', 'COUNTER_STAFF')

    if not (
        request.user.is_superuser
        or getattr(profile, 'role', None) in allowed_roles
    ):

        messages.error(
            request,
            'You are not authorized to verify tickets.'
        )

        return redirect('accounts:dashboard')

    context = {}

    if request.method == 'POST':

        qr_token = request.POST.get('qr_token', '').strip()

        if not qr_token:

            context['verification_status'] = 'INVALID'
            context['verification_message'] = 'Please enter a QR token.'

        else:

            try:
                token = uuid.UUID(qr_token)

            except (ValueError, TypeError, AttributeError):
                token = None

            if token is None:

                context['verification_status'] = 'INVALID'
                context['verification_message'] = (
                    'The QR token format is invalid.'
                )

            else:

                with transaction.atomic():

                    ticket = (
                        Ticket.objects
                        .select_for_update()
                        .select_related(
                            'booking_seat__booking',
                            'booking_seat__seat',
                            'booking_seat__trip__bus',
                            'booking_seat__trip__route',
                        )
                        .filter(qr_token=token)
                        .first()
                    )

                    if ticket is None:

                        context['verification_status'] = 'INVALID'
                        context['verification_message'] = (
                            'No ticket was found for this QR token.'
                        )

                    elif ticket.ticket_status == 'CANCELLED':

                        context['verification_status'] = 'CANCELLED'
                        context['verification_message'] = (
                            'This ticket has been cancelled. '
                            'Passenger boarding is not allowed.'
                        )
                        context['ticket'] = ticket

                    elif ticket.ticket_status == 'USED':

                        context['verification_status'] = 'USED'
                        context['verification_message'] = (
                            'This ticket has already been verified. '
                            'It cannot be used again.'
                        )
                        context['ticket'] = ticket

                    else:

                        booking_seat = ticket.booking_seat
                        booking = booking_seat.booking

                        payment_completed = booking.payments.filter(
                            payment_status='SUCCESS'
                        ).exists()

                        if (
                            booking.booking_status != 'CONFIRMED'
                            or not payment_completed
                            or not booking_seat.is_active
                        ):

                            context['verification_status'] = 'INVALID'
                            context['verification_message'] = (
                                'This ticket is not eligible for boarding. '
                                'The booking may be unpaid, cancelled, '
                                'or expired.'
                            )
                            context['ticket'] = ticket

                        else:

                            ticket.ticket_status = 'USED'
                            ticket.verified_at = timezone.now()
                            ticket.verified_by = request.user

                            ticket.save(
                                update_fields=[
                                    'ticket_status',
                                    'verified_at',
                                    'verified_by',
                                ]
                            )

                            context['verification_status'] = 'VALID'
                            context['verification_message'] = (
                                'Ticket verified successfully. '
                                'Passenger is allowed to board.'
                            )
                            context['ticket'] = ticket

    return render(
        request,
        'bookings/ticket_verification.html',
        context
    )