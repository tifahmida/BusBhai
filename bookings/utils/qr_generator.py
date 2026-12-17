
import qrcode
from io import BytesIO


def generate_ticket_qr(qr_token):
    """
    Generate a QR code using a ticket's unique QR token.
    Returns the QR image as an in-memory PNG file.
    """

    qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=4,
    )

    qr.add_data(str(qr_token))
    qr.make(fit=True)

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    qr_buffer = BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    return qr_buffer
