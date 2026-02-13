import requests
from django.conf import settings
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter


class RouteService:
    ORS_DIRECTIONS_URL = "https://api.openrouteservice.org/v2/directions/driving-car"
    ORS_GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"
    
    _geocoder = None
    
    @classmethod
    def get_geocoder(cls):
        if cls._geocoder is None:
            geolocator = Nominatim(user_agent="fuel_route_optimizer_v1")
            cls._geocoder = RateLimiter(geolocator.geocode, min_delay_seconds=0.5)
        return cls._geocoder
    
    @classmethod
    def geocode_location(cls, location_name):
        geocoder = cls.get_geocoder()
        location = geocoder(f"{location_name}, USA")
        if location:
            return {
                'lat': location.latitude,
                'lon': location.longitude,
                'address': location.address
            }
        return None
    
    @classmethod
    def get_route(cls, start_coords, end_coords):
        headers = {
            'Authorization': settings.ORS_API_KEY,
            'Content-Type': 'application/json'
        }
        
        body = {
            'coordinates': [
                [start_coords['lon'], start_coords['lat']],
                [end_coords['lon'], end_coords['lat']]
            ],
            'instructions': False,
            'geometry': True
        }
        
        response = requests.post(
            cls.ORS_DIRECTIONS_URL,
            json=body,
            headers=headers,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"ORS API error: {response.status_code} - {response.text}")
        
        data = response.json()
        
        if 'routes' not in data or len(data['routes']) == 0:
            raise Exception("No route found")
        
        route = data['routes'][0]
        summary = route['summary']
        
        distance_miles = summary['distance'] / 1609.34
        duration_hours = summary['duration'] / 3600
        
        geometry = route['geometry']
        
        return {
            'distance_miles': round(distance_miles, 2),
            'duration_hours': round(duration_hours, 2),
            'geometry': geometry,
            'bbox': route.get('bbox', [])
        }
    
    @classmethod
    def decode_polyline(cls, encoded):
        decoded = []
        index = 0
        lat = 0
        lng = 0
        
        while index < len(encoded):
            shift = 0
            result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1f) << shift
                shift += 5
                if b < 0x20:
                    break
            dlat = ~(result >> 1) if result & 1 else result >> 1
            lat += dlat
            
            shift = 0
            result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1f) << shift
                shift += 5
                if b < 0x20:
                    break
            dlng = ~(result >> 1) if result & 1 else result >> 1
            lng += dlng
            
            decoded.append({
                'lat': lat / 1e5,
                'lon': lng / 1e5
            })
        
        return decoded
    
    @classmethod
    def get_states_along_route(cls, geometry):
        coords = cls.decode_polyline(geometry)
        
        sample_size = min(20, len(coords))
        step = max(1, len(coords) // sample_size)
        sampled_coords = [coords[i] for i in range(0, len(coords), step)]
        
        states = set()
        geocoder = cls.get_geocoder()
        
        for coord in sampled_coords[:10]:
            try:
                location = geocoder(f"{coord['lat']}, {coord['lon']}")
                if location and location.address:
                    parts = location.address.split(',')
                    for part in parts:
                        part = part.strip()
                        if len(part) == 2 and part.isupper():
                            states.add(part)
                            break
                        state_mapping = cls._get_state_abbrev(part)
                        if state_mapping:
                            states.add(state_mapping)
                            break
            except Exception:
                continue
        
        return list(states)
    
    @classmethod
    def _get_state_abbrev(cls, state_name):
        state_map = {
            'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR',
            'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE',
            'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID',
            'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS',
            'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
            'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS',
            'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV',
            'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
            'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK',
            'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
            'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT',
            'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV',
            'Wisconsin': 'WI', 'Wyoming': 'WY'
        }
        return state_map.get(state_name)
