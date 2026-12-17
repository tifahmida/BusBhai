
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    Table,
    TableStyle,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from bookings.utils.qr_generator import generate_ticket_qr


def generate_ticket_pdf(ticket):
    """
    Generate a downloadable PDF for an individual passenger ticket.
    """

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TicketTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#173B67"),
    )

    story = []

    # Header
    story.append(Paragraph("BusBhai", title_style))
    story.append(Paragraph("Electronic Bus Ticket", styles["Heading2"]))
    story.append(Spacer(1, 15))

    # Related database information
    booking_seat = ticket.booking_seat
    booking = booking_seat.booking
    trip = booking_seat.trip
    bus = trip.bus
    route = trip.route

    ticket_data = [
        ["Ticket Number", str(ticket.ticket_number)],
        ["Booking Reference", str(booking.booking_reference)],
        ["Passenger Name", booking_seat.passenger_name],
        ["Passenger Phone", booking.passenger_phone],
        ["Seat Number", booking_seat.seat.seat_number],
        ["Bus Name", bus.bus_name],
        ["Bus Number", bus.bus_number],
        ["Bus Type", bus.bus_type],
        ["Route", f"{route.starting_point} to {route.destination}"],
        ["Departure", trip.departure_time.strftime("%d %b %Y, %I:%M %p")],
        ["Arrival", trip.arrival_time.strftime("%d %b %Y, %I:%M %p")],
        ["Fare", f"BDT {booking_seat.fare}"],
        ["Ticket Status", ticket.ticket_status],
    ]

    table = Table(ticket_data, colWidths=[45 * mm, 115 * mm])

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF5")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#173B67")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    story.append(table)
    story.append(Spacer(1, 20))

    # QR Code
    qr_buffer = generate_ticket_qr(ticket.qr_token)

    qr_image = Image(qr_buffer, width=40 * mm, height=40 * mm)
    story.append(qr_image)

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Present this QR code for ticket verification.",
            styles["Normal"],
        )
    )

    document.build(story)

    buffer.seek(0)

    return buffer
