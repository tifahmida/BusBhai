
from django.urls import path
from buses import views

app_name = 'buses'

urlpatterns = [
    path('search/', views.search_trips, name='search_trips'),
]
