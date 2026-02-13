from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings

from .services.route_service import RouteService
from .services.dijkstra_optimizer import DijkstraFuelOptimizer


class RouteView(APIView):
    
    def post(self, request):
        start_location = request.data.get('start')
        end_location = request.data.get('end')
        
        if not start_location or not end_location:
            return Response(
                {'error': 'Both "start" and "end" locations are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            start_coords = RouteService.geocode_location(start_location)
            if not start_coords:
                return Response(
                    {'error': f'Could not find location: {start_location}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            end_coords = RouteService.geocode_location(end_location)
            if not end_coords:
                return Response(
                    {'error': f'Could not find location: {end_location}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            route_info = RouteService.get_route(start_coords, end_coords)
            
            route_coords = RouteService.decode_polyline(route_info['geometry'])
            
            fuel_optimization = DijkstraFuelOptimizer.find_optimal_stops(
                route_coords,
                route_info['distance_miles'],
                start_coords,
                end_coords
            )
            
            map_url = self._generate_map_url(
                start_coords, 
                end_coords, 
                fuel_optimization.get('fuel_stops', [])
            )
            
            response_data = {
                'route': {
                    'start': {
                        'query': start_location,
                        'resolved_address': start_coords['address'],
                        'coordinates': {
                            'lat': start_coords['lat'],
                            'lon': start_coords['lon']
                        }
                    },
                    'end': {
                        'query': end_location,
                        'resolved_address': end_coords['address'],
                        'coordinates': {
                            'lat': end_coords['lat'],
                            'lon': end_coords['lon']
                        }
                    },
                    'distance_miles': route_info['distance_miles'],
                    'duration_hours': route_info['duration_hours'],
                    'map_url': map_url
                },
                'fuel_summary': {
                    'vehicle_range_miles': settings.VEHICLE_RANGE_MILES,
                    'vehicle_mpg': settings.VEHICLE_MPG,
                    'total_gallons_needed': fuel_optimization['total_gallons'],
                    'total_fuel_cost_usd': fuel_optimization['total_fuel_cost'],
                    'number_of_stops': fuel_optimization['num_stops'],
                    'algorithm': fuel_optimization.get('algorithm', 'unknown'),
                    'stations_considered': fuel_optimization.get('stations_considered', 0)
                },
                'fuel_stops': fuel_optimization['fuel_stops']
            }
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            import traceback
            return Response(
                {'error': str(e), 'traceback': traceback.format_exc()},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _generate_map_url(self, start_coords, end_coords, bbox):
        start_lat = start_coords['lat']
        start_lon = start_coords['lon']
        end_lat = end_coords['lat']
        end_lon = end_coords['lon']
        
        osm_url = (
            f"https://www.openstreetmap.org/directions?"
            f"engine=fossgis_osrm_car&"
            f"route={start_lat},{start_lon};{end_lat},{end_lon}"
        )
        
        return osm_url
