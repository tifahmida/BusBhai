
import json

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from support.models import Complaint, ChatConversation, ChatMessage
from support.forms import ComplaintForm
from support.ai_service import generate_bot_response


@login_required
def submit_complaint_view(request):

    if request.method == 'POST':

        form = ComplaintForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():

            complaint = form.save(commit=False)
            complaint.passenger = request.user
            complaint.complaint_status = 'PENDING'
            complaint.save()

            messages.success(
                request,
                'Your complaint has been submitted successfully.'
            )

            return redirect('support:my_complaints')

    else:

        form = ComplaintForm(
            user=request.user
        )

    return render(
        request,
        'support/submit_complaint.html',
        {
            'form': form,
        }
    )


@login_required
def my_complaints_view(request):

    complaints = Complaint.objects.filter(
        passenger=request.user
    ).select_related(
        'booking'
    ).order_by('-created_at')

    return render(
        request,
        'support/my_complaints.html',
        {
            'complaints': complaints,
        }
    )




@login_required
@require_POST
def chatbot_message_view(request):

    try:

        
        data = json.loads(request.body)

        user_message = data.get('message', '').strip()

        conversation_id = data.get('conversation_id')

        
        if not user_message:

            return JsonResponse(
                {
                    'success': False,
                    'error': 'Please enter a message.'
                },
                status=400
            )

        if len(user_message) > 2000:

            return JsonResponse(
                {
                    'success': False,
                    'error': 'Message cannot exceed 2000 characters.'
                },
                status=400
            )

        
        if conversation_id:

            conversation = get_object_or_404(
                ChatConversation,
                id=conversation_id,
                user=request.user
            )

        else:

            conversation = ChatConversation.objects.create(
                user=request.user,
                title=user_message[:150]
            )

    
        ChatMessage.objects.create(
            conversation=conversation,
            sender_type='USER',
            message=user_message
        )

        
        previous_messages = conversation.messages.order_by(
            '-created_at'
        )[:12]

        conversation_history = [
            {
                'sender': message.sender_type,
                'message': message.message
            }
            for message in reversed(previous_messages)
        ]

        
        bot_reply = generate_bot_response(
            conversation_history
        )

        
        ChatMessage.objects.create(
            conversation=conversation,
            sender_type='BOT',
            message=bot_reply
        )

        
        return JsonResponse(
            {
                'success': True,
                'conversation_id': conversation.id,
                'reply': bot_reply
            }
        )

    except json.JSONDecodeError:

        return JsonResponse(
            {
                'success': False,
                'error': 'Invalid request data.'
            },
            status=400
        )
@login_required
def chatbot_page_view(request):

    return render(
        request,
        'support/chatbot.html'
    )
