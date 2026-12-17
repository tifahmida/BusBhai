
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from bookings.models import Ticket
from bookings.utils.pdf_generator import generate_ticket_pdf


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
        raise Http404("Ticket is not available.")

    
    successful_payment = booking.payments.filter(
        payment_status='SUCCESS'
    ).exists()

    if not successful_payment:
        raise Http404("Payment has not been completed.")

    
    if ticket.ticket_status == 'CANCELLED':
        raise Http404("This ticket has been cancelled.")

    
    pdf_buffer = generate_ticket_pdf(ticket)

    
    return FileResponse(
        pdf_buffer,
        as_attachment=True,
        filename=f"BusBhai_Ticket_{ticket.ticket_number}.pdf",
        content_type='application/pdf',
    )
