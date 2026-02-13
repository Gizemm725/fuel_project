from django.conf import settings
from .fuel_data import FuelDataService
from .route_service import RouteService
import math


class FuelOptimizer:
    
    @classmethod
    def optimize_fuel_stops(cls, route_info, start_location, end_location):
        distance_miles = route_info['distance_miles']
        geometry = route_info['geometry']
        
        vehicle_range = settings.VEHICLE_RANGE_MILES
        mpg = settings.VEHICLE_MPG
        
        total_gallons_needed = distance_miles / mpg
        
        num_stops_needed = math.ceil(distance_miles / vehicle_range) - 1
        
        if num_stops_needed <= 0:
            return {
                'fuel_stops': [],
                'total_fuel_cost': 0,
                'total_gallons': round(total_gallons_needed, 2),
                'num_stops': 0,
                'states_on_route': [],
                'message': 'No fuel stops needed - destination within vehicle range'
            }
        
        states_on_route = RouteService.get_states_along_route(geometry)
        
        if not states_on_route:
            states_on_route = cls._estimate_states_from_locations(start_location, end_location)
        
        candidate_stations = FuelDataService.get_stations_by_states(states_on_route)
        
        if not candidate_stations:
            all_stations = FuelDataService.get_all_stations()
            candidate_stations = sorted(all_stations, key=lambda x: x['Retail Price'])[:50]
        
        candidate_stations = sorted(candidate_stations, key=lambda x: x['Retail Price'])
        
        fuel_stops = []
        segment_distance = distance_miles / (num_stops_needed + 1)
        
        used_stations = set()
        
        for i in range(num_stops_needed):
            approximate_mile = segment_distance * (i + 1)
            
            best_station = None
            for station in candidate_stations:
                station_id = station['OPIS Truckstop ID']
                if station_id not in used_stations:
                    best_station = station
                    used_stations.add(station_id)
                    break
            
            if best_station:
                gallons_at_stop = vehicle_range / mpg
                cost_at_stop = gallons_at_stop * best_station['Retail Price']
                
                fuel_stops.append({
                    'stop_number': i + 1,
                    'approximate_mile_marker': round(approximate_mile, 1),
                    'station_id': best_station['OPIS Truckstop ID'],
                    'station_name': best_station['Truckstop Name'],
                    'address': best_station['Address'],
                    'city': best_station['City'],
                    'state': best_station['State'],
                    'price_per_gallon': round(best_station['Retail Price'], 3),
                    'gallons_to_fill': round(gallons_at_stop, 2),
                    'cost_at_stop': round(cost_at_stop, 2)
                })
        
        total_fuel_cost = sum(stop['cost_at_stop'] for stop in fuel_stops)
        
        remaining_distance = distance_miles - (segment_distance * num_stops_needed)
        remaining_gallons = remaining_distance / mpg
        
        if fuel_stops:
            avg_price = sum(stop['price_per_gallon'] for stop in fuel_stops) / len(fuel_stops)
        else:
            avg_price = 3.50
        
        initial_fuel_cost = (segment_distance / mpg) * avg_price
        total_fuel_cost += initial_fuel_cost
        
        return {
            'fuel_stops': fuel_stops,
            'total_fuel_cost': round(total_fuel_cost, 2),
            'total_gallons': round(total_gallons_needed, 2),
            'states_on_route': states_on_route,
            'num_stops': len(fuel_stops)
        }
    
    @classmethod
    def _estimate_states_from_locations(cls, start_location, end_location):
        common_route_states = {
            ('CA', 'NY'): ['CA', 'AZ', 'NM', 'TX', 'OK', 'AR', 'TN', 'VA', 'PA', 'NJ', 'NY'],
            ('NY', 'CA'): ['NY', 'NJ', 'PA', 'OH', 'IN', 'IL', 'MO', 'KS', 'CO', 'UT', 'NV', 'CA'],
            ('TX', 'FL'): ['TX', 'LA', 'MS', 'AL', 'FL'],
            ('FL', 'TX'): ['FL', 'AL', 'MS', 'LA', 'TX'],
        }
        
        return ['TX', 'OK', 'AR', 'TN', 'VA', 'IL', 'IN', 'OH', 'PA', 'NJ', 'NY', 'CA', 'AZ', 'NM', 'CO', 'KS', 'MO', 'IA', 'NE', 'WY']
