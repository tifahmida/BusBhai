from django.contrib import admin
from .models import Complaint, ChatConversation, ChatMessage

admin.site.register(Complaint)
admin.site.register(ChatConversation)
admin.site.register(ChatMessage)