
from django.urls import path

from support import views


app_name = 'support'


urlpatterns = [

    
    path(
        'submit/',
        views.submit_complaint_view,
        name='submit_complaint'
    ),

    
    path(
        'my-complaints/',
        views.my_complaints_view,
        name='my_complaints'
    ),

    
    path(
        'chatbot/message/',
        views.chatbot_message_view,
        name='chatbot_message'
    ),

    path(
        'chatbot/',
        views.chatbot_page_view,
        name='chatbot'
    ),

]
