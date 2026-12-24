from django.shortcuts import render
from django.utils.dateparse import parse_date

from buses.models import Trip


def search_trips(request):

    origin = request.GET.get('origin', '').strip()
    destination = request.GET.get('destination', '').strip()
    travel_date = request.GET.get('travel_date', '').strip()

    trips = Trip.objects.none()
    error_message = ''

    if origin and destination and travel_date:

        parsed_date = parse_date(travel_date)

        if parsed_date is None:
            error_message = 'Please enter a valid journey date.'

        elif origin.casefold() == destination.casefold():
            error_message = 'Starting point and destination cannot be the same.'

        else:
            trips = Trip.objects.select_related(
                'bus',
                'route'
            ).filter(
                route__starting_point__iexact=origin,
                route__destination__iexact=destination,
                departure_time__date=parsed_date,
                status='SCHEDULED',
                bus__is_active=True,
                route__is_active=True
            ).order_by('departure_time')

    elif any([origin, destination, travel_date]):
        error_message = 'Please provide starting point, destination and journey date.'

    context = {
        'trips': trips,
        'origin': origin,
        'destination': destination,
        'travel_date': travel_date,
        'error_message': error_message,
        'searched': bool(origin and destination and travel_date),
    }

    return render(request, 'buses/search_results.html', context)