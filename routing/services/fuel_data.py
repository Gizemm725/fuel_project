import pandas as pd
from django.conf import settings
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
import re


class FuelDataService:
    _stations = None
    _stations_by_state = None
    _geocoder = None
    
    @classmethod
    def load_data(cls):
        if cls._stations is not None:
            return
        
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
        
        df['highway'] = df['Address'].apply(cls._extract_highway)
        
        cls._stations = df.to_dict('records')
        
        cls._stations_by_state = {}
        for station in cls._stations:
            state = station['State']
            if state not in cls._stations_by_state:
                cls._stations_by_state[state] = []
            cls._stations_by_state[state].append(station)
        
        for state in cls._stations_by_state:
            cls._stations_by_state[state].sort(key=lambda x: x['Retail Price'])
        
        print(f"Loaded {len(cls._stations)} unique fuel stations from {len(cls._stations_by_state)} states")
    
    @classmethod
    def _extract_highway(cls, address):
        if pd.isna(address):
            return None
        highways = re.findall(r'I-\d+', address)
        if highways:
            return highways[0]
        us_routes = re.findall(r'US-\d+', address)
        if us_routes:
            return us_routes[0]
        return None
    
    @classmethod
    def get_stations_by_states(cls, states):
        if cls._stations is None:
            cls.load_data()
        
        result = []
        for state in states:
            state = state.upper().strip()
            if state in cls._stations_by_state:
                result.extend(cls._stations_by_state[state])
        return result
    
    @classmethod
    def get_cheapest_stations_by_state(cls, state, limit=5):
        if cls._stations is None:
            cls.load_data()
        
        state = state.upper().strip()
        if state not in cls._stations_by_state:
            return []
        return cls._stations_by_state[state][:limit]
    
    @classmethod
    def get_all_stations(cls):
        if cls._stations is None:
            cls.load_data()
        return cls._stations
    
    @classmethod
    def get_geocoder(cls):
        if cls._geocoder is None:
            geolocator = Nominatim(user_agent="fuel_route_optimizer")
            cls._geocoder = RateLimiter(geolocator.geocode, min_delay_seconds=1)
        return cls._geocoder
