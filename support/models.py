
from django.db import models
from django.conf import settings


class Complaint(models.Model):

    COMPLAINT_CATEGORIES = [
        ('OVERCHARGE', 'Overcharging'),
        ('BOOKING', 'Booking Issue'),
        ('PAYMENT', 'Payment Issue'),
        ('OTHER', 'Other'),
    ]

    COMPLAINT_STATUS = [
        ('PENDING', 'Pending'),
        ('UNDER_REVIEW', 'Under Review'),
        ('RESOLVED', 'Resolved'),
        ('REJECTED', 'Rejected'),
    ]

    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='complaints'
    )

    booking = models.ForeignKey(
        'bookings.Booking',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='complaints'
    )

    category = models.CharField(
        max_length=15,
        choices=COMPLAINT_CATEGORIES
    )

    description = models.TextField()

    reported_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    expected_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    complaint_status = models.CharField(
        max_length=15,
        choices=COMPLAINT_STATUS,
        default='PENDING'
    )

    admin_response = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Complaint #{self.id} - {self.category}"


class ChatConversation(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='chat_conversations'
    )

    title = models.CharField(
        max_length=150,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversation #{self.id}"


class ChatMessage(models.Model):

    SENDER_TYPES = [
        ('USER', 'User'),
        ('BOT', 'Chatbot'),
    ]

    conversation = models.ForeignKey(
        ChatConversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )

    sender_type = models.CharField(
        max_length=10,
        choices=SENDER_TYPES
    )

    message = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender_type} - Conversation #{self.conversation_id}"
