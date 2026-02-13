import heapq
from django.conf import settings
from .spatial_service import SpatialService


class DijkstraFuelOptimizer:
    
    @classmethod
    def find_optimal_stops(cls, route_coords, total_distance, start_coords, end_coords):
        vehicle_range = settings.VEHICLE_RANGE_MILES
        mpg = settings.VEHICLE_MPG
        
        if total_distance <= vehicle_range:
            return {
                'fuel_stops': [],
                'total_fuel_cost': 0,
                'total_gallons': round(total_distance / mpg, 2),
                'num_stops': 0,
                'algorithm': 'direct',
                'message': 'No fuel stops needed - destination within vehicle range'
            }
        
        corridor_stations = SpatialService.find_stations_along_route(
            route_coords, 
            corridor_width_miles=100
        )
        
        if not corridor_stations:
            return cls._fallback_optimization(total_distance, mpg, vehicle_range)
        
        cumulative_distances = SpatialService.calculate_cumulative_distances(route_coords)
        
        for station in corridor_stations:
            station['mile_marker'] = SpatialService.find_station_mile_marker(
                station, route_coords, cumulative_distances
            )
        
        corridor_stations = sorted(corridor_stations, key=lambda x: x['mile_marker'])
        
        optimal_stops = cls._dijkstra_shortest_path(
            corridor_stations, 
            total_distance, 
            vehicle_range, 
            mpg
        )
        
        if optimal_stops is None:
            optimal_stops = cls._greedy_corridor_optimization(
                corridor_stations, total_distance, vehicle_range, mpg
            )
            algorithm = 'greedy'
        else:
            algorithm = 'dijkstra'
        
        total_gallons = total_distance / mpg
        total_cost = sum(stop['cost_at_stop'] for stop in optimal_stops)
        
        initial_segment = optimal_stops[0]['mile_marker'] if optimal_stops else total_distance
        initial_gallons = initial_segment / mpg
        avg_price = sum(s['price_per_gallon'] for s in optimal_stops) / len(optimal_stops) if optimal_stops else 3.50
        total_cost += initial_gallons * avg_price
        
        return {
            'fuel_stops': optimal_stops,
            'total_fuel_cost': round(total_cost, 2),
            'total_gallons': round(total_gallons, 2),
            'num_stops': len(optimal_stops),
            'algorithm': algorithm,
            'stations_considered': len(corridor_stations)
        }
    
    @classmethod
    def _dijkstra_shortest_path(cls, stations, total_distance, vehicle_range, mpg):
        nodes = ['START'] + [s['opis_id'] for s in stations] + ['END']
        station_map = {s['opis_id']: s for s in stations}
        
        station_map['START'] = {'mile_marker': 0, 'retail_price': 0}
        station_map['END'] = {'mile_marker': total_distance, 'retail_price': 0}
        
        graph = {node: [] for node in nodes}
        
        for i, from_node in enumerate(nodes[:-1]):
            from_station = station_map[from_node]
            from_mile = from_station['mile_marker']
            
            for to_node in nodes[i+1:]:
                to_station = station_map[to_node]
                to_mile = to_station['mile_marker']
                
                distance = to_mile - from_mile
                
                if 0 < distance <= vehicle_range:
                    gallons_needed = distance / mpg
                    
                    if to_node == 'END':
                        cost = 0
                    else:
                        cost = gallons_needed * float(to_station['retail_price'])
                    
                    graph[from_node].append((to_node, cost, distance))
        
        distances = {node: float('inf') for node in nodes}
        distances['START'] = 0
        previous = {node: None for node in nodes}
        
        pq = [(0, 'START')]
        
        while pq:
            current_dist, current_node = heapq.heappop(pq)
            
            if current_dist > distances[current_node]:
                continue
            
            if current_node == 'END':
                break
            
            for neighbor, cost, _ in graph[current_node]:
                new_dist = current_dist + cost
                
                if new_dist < distances[neighbor]:
                    distances[neighbor] = new_dist
                    previous[neighbor] = current_node
                    heapq.heappush(pq, (new_dist, neighbor))
        
        path = []
        current = 'END'
        while current and current != 'START':
            if current != 'END':
                path.append(current)
            current = previous[current]
        
        path.reverse()
        
        if not path and total_distance > vehicle_range:
            return None
        
        result = []
        for i, station_id in enumerate(path):
            station = station_map[station_id]
            
            if i < len(path) - 1:
                next_station = station_map[path[i+1]]
                distance_to_next = next_station['mile_marker'] - station['mile_marker']
            else:
                distance_to_next = total_distance - station['mile_marker']
            
            gallons_to_fill = distance_to_next / mpg
            cost_at_stop = gallons_to_fill * float(station['retail_price'])
            
            result.append({
                'stop_number': i + 1,
                'mile_marker': round(station['mile_marker'], 1),
                'station_id': station_id,
                'station_name': station['name'],
                'address': station['address'],
                'city': station['city'],
                'state': station['state'],
                'latitude': station['latitude'],
                'longitude': station['longitude'],
                'price_per_gallon': round(float(station['retail_price']), 3),
                'gallons_to_fill': round(gallons_to_fill, 2),
                'cost_at_stop': round(cost_at_stop, 2)
            })
        
        return result
    
    @classmethod
    def _greedy_corridor_optimization(cls, corridor_stations, total_distance, vehicle_range, mpg):
        """
        Greedy algorithm: Select cheapest station in each segment along the route.
        Used when Dijkstra cannot find a valid path due to gaps in station coverage.
        """
        num_stops = int(total_distance // vehicle_range)
        if num_stops == 0:
            return []
        
        segment_length = total_distance / (num_stops + 1)
        stops = []
        used_stations = set()
        
        for i in range(num_stops):
            segment_start = segment_length * i
            segment_end = segment_length * (i + 2)
            
            candidates = [
                s for s in corridor_stations 
                if segment_start <= s['mile_marker'] <= segment_end
                and s['opis_id'] not in used_stations
            ]
            
            if not candidates:
                candidates = [
                    s for s in corridor_stations 
                    if s['opis_id'] not in used_stations
                ]
            
            if not candidates:
                continue
            
            best = min(candidates, key=lambda x: float(x['retail_price']))
            used_stations.add(best['opis_id'])
            
            if i < num_stops - 1:
                distance_to_next = segment_length
            else:
                distance_to_next = total_distance - best['mile_marker']
            
            gallons_to_fill = min(vehicle_range / mpg, distance_to_next / mpg + 10)
            cost_at_stop = gallons_to_fill * float(best['retail_price'])
            
            stops.append({
                'stop_number': i + 1,
                'mile_marker': round(best['mile_marker'], 1),
                'station_id': best['opis_id'],
                'station_name': best['name'],
                'address': best['address'],
                'city': best['city'],
                'state': best['state'],
                'latitude': best['latitude'],
                'longitude': best['longitude'],
                'price_per_gallon': round(float(best['retail_price']), 3),
                'gallons_to_fill': round(gallons_to_fill, 2),
                'cost_at_stop': round(cost_at_stop, 2)
            })
        
        return stops
    
    @classmethod
    def _fallback_optimization(cls, total_distance, mpg, vehicle_range):
        from .fuel_data import FuelDataService
        
        num_stops = int(total_distance // vehicle_range)
        all_stations = FuelDataService.get_all_stations()
        cheapest = sorted(all_stations, key=lambda x: x['Retail Price'])[:num_stops]
        
        stops = []
        for i, station in enumerate(cheapest):
            mile_marker = (i + 1) * (total_distance / (num_stops + 1))
            gallons = vehicle_range / mpg
            cost = gallons * station['Retail Price']
            
            stops.append({
                'stop_number': i + 1,
                'mile_marker': round(mile_marker, 1),
                'station_id': station['OPIS Truckstop ID'],
                'station_name': station['Truckstop Name'],
                'address': station['Address'],
                'city': station['City'],
                'state': station['State'],
                'price_per_gallon': round(station['Retail Price'], 3),
                'gallons_to_fill': round(gallons, 2),
                'cost_at_stop': round(cost, 2)
            })
        
        total_cost = sum(s['cost_at_stop'] for s in stops)
        
        return {
            'fuel_stops': stops,
            'total_fuel_cost': round(total_cost, 2),
            'total_gallons': round(total_distance / mpg, 2),
            'num_stops': len(stops),
            'algorithm': 'fallback',
            'message': 'Used fallback - no geocoded stations found along route'
        }
