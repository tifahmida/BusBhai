

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('bookings/', include('bookings.urls')),
    path('buses/', include('buses.urls')),
    path('payments/', include('payments.urls')),
    path('support/', include('support.urls')),

]