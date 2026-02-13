import pandas as pd
import re
from django.core.management.base import BaseCommand
from django.conf import settings
from routing.models import FuelStation


class Command(BaseCommand):
    help = 'Load fuel stations from CSV into PostgreSQL database'

    def handle(self, *args, **options):
        self.stdout.write('Loading fuel stations from CSV...')
        
        df = pd.read_csv(settings.FUEL_PRICES_CSV)
        
        df.columns = df.columns.str.strip()
        df['City'] = df['City'].str.strip()
        df['State'] = df['State'].str.strip()
        df['Address'] = df['Address'].str.strip()
        df['Truckstop Name'] = df['Truckstop Name'].str.strip()
        
        df = df.groupby(['OPIS Truckstop ID', 'Truckstop Name', 'Address', 'City', 'State']).agg({
            'Retail Price': 'min',
            'Rack ID': 'first'
        }).reset_index()
        
        created_count = 0
        updated_count = 0
        
        for _, row in df.iterrows():
            highway = self._extract_highway(row['Address'])
            
            station, created = FuelStation.objects.update_or_create(
                opis_id=row['OPIS Truckstop ID'],
                defaults={
                    'name': row['Truckstop Name'],
                    'address': row['Address'],
                    'city': row['City'],
                    'state': row['State'],
                    'rack_id': row['Rack ID'] if pd.notna(row['Rack ID']) else None,
                    'retail_price': row['Retail Price'],
                    'highway': highway,
                }
            )
            
            if created:
                created_count += 1
            else:
                updated_count += 1
        
        self.stdout.write(self.style.SUCCESS(
            f'Successfully loaded {created_count} new stations, updated {updated_count} existing stations'
        ))
    
    def _extract_highway(self, address):
        if pd.isna(address):
            return None
        highways = re.findall(r'I-\d+', address)
        if highways:
            return highways[0]
        us_routes = re.findall(r'US-\d+', address)
        if us_routes:
            return us_routes[0]
        return None
