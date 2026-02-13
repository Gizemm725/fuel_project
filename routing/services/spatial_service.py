import numpy as np
from scipy.spatial import cKDTree
from routing.models import FuelStation
from math import radians, cos, sin, asin, sqrt


class SpatialService:
    _kdtree = None
    _stations_data = None
    
    EARTH_RADIUS_MILES = 3959
    
    @classmethod
    def build_index(cls):
        stations = FuelStation.objects.filter(
            is_geocoded=True,
            latitude__isnull=False,
            longitude__isnull=False
        ).values('id', 'opis_id', 'name', 'address', 'city', 'state', 
                 'retail_price', 'latitude', 'longitude', 'highway')
        
        cls._stations_data = list(stations)
        
        if not cls._stations_data:
            print("Warning: No geocoded stations found!")
            return
        
        coords = np.array([
            [cls._to_radians(s['latitude']), cls._to_radians(s['longitude'])] 
            for s in cls._stations_data
        ])
        
        cls._kdtree = cKDTree(coords)
        print(f"Built KD-Tree with {len(cls._stations_data)} stations")
    
    @classmethod
    def _to_radians(cls, degrees):
        return radians(degrees)
    
    @classmethod
    def haversine_distance(cls, lat1, lon1, lat2, lon2):
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        
        return cls.EARTH_RADIUS_MILES * c
    
    @classmethod
    def find_stations_near_point(cls, lat, lon, radius_miles=50):
        if cls._kdtree is None:
            cls.build_index()
        
        if cls._kdtree is None:
            return []
        
        radius_radians = radius_miles / cls.EARTH_RADIUS_MILES
        
        point = np.array([radians(lat), radians(lon)])
        
        indices = cls._kdtree.query_ball_point(point, radius_radians)
        
        results = []
        for idx in indices:
            station = cls._stations_data[idx]
            distance = cls.haversine_distance(
                lat, lon, 
                station['latitude'], station['longitude']
            )
            results.append({
                **station,
                'distance_from_point': round(distance, 2)
            })
        
        return sorted(results, key=lambda x: x['retail_price'])
    
    @classmethod
    def find_stations_along_route(cls, route_coords, corridor_width_miles=30):
        if cls._kdtree is None:
            cls.build_index()
        
        if cls._kdtree is None:
            return []
        
        found_stations = {}
        
        sample_interval = max(1, len(route_coords) // 50)
        sampled_coords = route_coords[::sample_interval]
        
        for coord in sampled_coords:
            nearby = cls.find_stations_near_point(
                coord['lat'], coord['lon'], 
                radius_miles=corridor_width_miles
            )
            for station in nearby:
                station_id = station['opis_id']
                if station_id not in found_stations:
                    found_stations[station_id] = station
        
        return list(found_stations.values())
    
    @classmethod
    def calculate_cumulative_distances(cls, route_coords):
        distances = [0]
        total = 0
        
        for i in range(1, len(route_coords)):
            d = cls.haversine_distance(
                route_coords[i-1]['lat'], route_coords[i-1]['lon'],
                route_coords[i]['lat'], route_coords[i]['lon']
            )
            total += d
            distances.append(total)
        
        return distances
    
    @classmethod
    def find_station_mile_marker(cls, station, route_coords, cumulative_distances):
        min_dist = float('inf')
        mile_marker = 0
        
        sample_interval = max(1, len(route_coords) // 100)
        
        for i in range(0, len(route_coords), sample_interval):
            coord = route_coords[i]
            dist = cls.haversine_distance(
                station['latitude'], station['longitude'],
                coord['lat'], coord['lon']
            )
            if dist < min_dist:
                min_dist = dist
                mile_marker = cumulative_distances[i]
        
        return mile_marker
