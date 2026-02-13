import time
from django.core.management.base import BaseCommand
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from routing.models import FuelStation


class Command(BaseCommand):
    help = 'Geocode fuel stations that do not have coordinates'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=100,
            help='Maximum number of stations to geocode per run'
        )
        parser.add_argument(
            '--state',
            type=str,
            default=None,
            help='Only geocode stations in this state'
        )

    def handle(self, *args, **options):
        limit = options['limit']
        state_filter = options['state']
        
        queryset = FuelStation.objects.filter(is_geocoded=False)
        if state_filter:
            queryset = queryset.filter(state=state_filter.upper())
        
        stations = queryset[:limit]
        total = stations.count()
        
        if total == 0:
            self.stdout.write(self.style.SUCCESS('All stations are already geocoded!'))
            return
        
        self.stdout.write(f'Geocoding {total} stations...')
        
        geolocator = Nominatim(user_agent="fuel_route_optimizer_v2")
        geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1.1)
        
        success_count = 0
        fail_count = 0
        
        for i, station in enumerate(stations):
            try:
                query = f"{station.city}, {station.state}, USA"
                location = geocode(query)
                
                if location:
                    station.latitude = location.latitude
                    station.longitude = location.longitude
                    station.is_geocoded = True
                    station.save()
                    success_count += 1
                    self.stdout.write(f'[{i+1}/{total}] {station.name}: {location.latitude}, {location.longitude}')
                else:
                    fail_count += 1
                    self.stdout.write(self.style.WARNING(f'[{i+1}/{total}] {station.name}: Location not found'))
                    station.is_geocoded = True
                    station.save()
                    
            except Exception as e:
                fail_count += 1
                self.stdout.write(self.style.ERROR(f'[{i+1}/{total}] {station.name}: Error - {str(e)}'))
        
        self.stdout.write(self.style.SUCCESS(
            f'Geocoding complete: {success_count} success, {fail_count} failed'
        ))
