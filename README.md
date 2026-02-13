# Fuel Route Optimizer API

A production-ready Django REST API that calculates **optimal fuel stops** along a route in the USA using **Dijkstra's algorithm**, minimizing total fuel costs based on real fuel prices and spatial analysis.

## Features

- **Dijkstra's Algorithm** for mathematically optimal fuel stop selection
- **PostgreSQL Database** with 6,700+ fuel stations
- **KD-Tree Spatial Indexing** (SciPy) for fast station lookup along route corridor
- **Route calculation** between any two US locations via OpenRouteService
- **Cost optimization** based on actual fuel prices from CSV data
- **500-mile vehicle range** with automatic multi-stop planning
- **10 MPG fuel consumption** calculation
- **Interactive map URL** for route visualization

## Quick Start (Docker - Recommended)

### Option 1: Docker (Easiest)

```bash
# Clone the repository
git clone <repository-url>
cd fuel_project

# Start with Docker Compose (includes PostgreSQL + all data)
docker-compose up --build
```

That's it! API is running at `http://localhost:8000/api/route/`

The Docker setup includes:
- PostgreSQL database with **6,738 pre-geocoded fuel stations**
- Django API server
- All dependencies installed

---

### Option 2: Manual Setup

#### 1. Install Dependencies

```bash
cd fuel_project
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

#### 2. Setup PostgreSQL Database

```bash
# Start PostgreSQL service
# Create database:
psql -U postgres -c "CREATE DATABASE fuel_route_db;"

# Run migrations
python manage.py migrate

# Load fuel stations from CSV
python manage.py load_stations

# Geocode stations (one-time setup, takes ~2 hours for all 7000)
python manage.py geocode_stations
```

#### 3. Get OpenRouteService API Key

1. Go to https://openrouteservice.org/dev/#/signup
2. Create a free account
3. Copy your API key
4. Set environment variable or edit `fuel_api/settings.py`

#### 4. Run the Server

```bash
python manage.py runserver 8000
```

## API Usage

### Endpoint

```
POST http://localhost:8000/api/route/
```

### Request Body

```json
{
    "start": "Los Angeles, CA",
    "end": "New York, NY"
}
```

### Example Response

```json
{
    "route": {
        "start": {
            "query": "Los Angeles, CA",
            "resolved_address": "Los Angeles, Los Angeles County, California, USA",
            "coordinates": {"lat": 34.0549, "lon": -118.2426}
        },
        "end": {
            "query": "New York, NY",
            "resolved_address": "New York, New York, USA",
            "coordinates": {"lat": 40.7128, "lon": -74.006}
        },
        "distance_miles": 2775.5,
        "duration_hours": 40.2,
        "map_url": "https://www.openstreetmap.org/directions?..."
    },
    "fuel_summary": {
        "vehicle_range_miles": 500,
        "vehicle_mpg": 10,
        "total_gallons_needed": 277.55,
        "total_fuel_cost_usd": 875.32,
        "number_of_stops": 5,
        "states_on_route": ["CA", "AZ", "NM", "TX", "OK", "AR", "TN", "VA", "PA", "NJ", "NY"]
    },
    "fuel_stops": [
        {
            "stop_number": 1,
            "approximate_mile_marker": 462.6,
            "station_id": 174,
            "station_name": "Hop-In Food Stores",
            "address": "US-59 & SR-224",
            "city": "Nacogdoches",
            "state": "TX",
            "price_per_gallon": 2.859,
            "gallons_to_fill": 50.0,
            "cost_at_stop": 142.95
        }
    ]
}
```

## Testing with Postman

1. Open Postman
2. Create new POST request to `http://localhost:8000/api/route/`
3. Set Headers: `Content-Type: application/json`
4. Set Body (raw JSON):
```json
{
    "start": "Chicago, IL",
    "end": "Miami, FL"
}
```
5. Send request

## Configuration

Edit `fuel_api/settings.py` to change:

- `VEHICLE_RANGE_MILES` - Maximum miles before refueling (default: 500)
- `VEHICLE_MPG` - Miles per gallon (default: 10)
- `ORS_API_KEY` - Your OpenRouteService API key

## Project Structure

```
fuel_project/
├── venv/                          # Virtual environment
├── manage.py
├── requirements.txt
├── fuel-prices-for-be-assessment.csv
├── fuel_api/
│   ├── settings.py                # PostgreSQL & API config
│   ├── urls.py
│   └── wsgi.py
└── routing/
    ├── models.py                  # FuelStation model
    ├── views.py                   # REST API endpoint
    ├── urls.py
    ├── management/commands/
    │   ├── load_stations.py       # CSV → PostgreSQL loader
    │   └── geocode_stations.py    # Coordinate geocoding
    └── services/
        ├── route_service.py       # OpenRouteService API
        ├── spatial_service.py     # KD-Tree spatial queries
        └── dijkstra_optimizer.py  # Dijkstra algorithm
```

## Algorithm

The API uses **Dijkstra's shortest path algorithm** to find the optimal fuel stops:

1. **Route Retrieval**: Get route polyline from OpenRouteService (1 API call)
2. **Spatial Query**: Find all fuel stations within 100-mile corridor of route using KD-Tree
3. **Graph Construction**: Build weighted graph where:
   - Nodes = Start + Fuel Stations + End
   - Edges = Reachable stations (within 500-mile range)
   - Weight = (distance / MPG) × fuel_price
4. **Dijkstra**: Find minimum cost path from Start to End
5. **Result**: Optimal sequence of fuel stops minimizing total cost

## API Calls

This implementation makes **minimal external API calls**:
- **1 call** to OpenRouteService for route calculation
- **0 calls** during optimization (all data in PostgreSQL)
- Geocoding is a one-time setup process

## Tech Stack

- **Django 4.2** - Web framework
- **Django REST Framework** - API
- **PostgreSQL** - Database
- **SciPy** - KD-Tree spatial indexing
- **NetworkX-style Dijkstra** - Path optimization
- **OpenRouteService** - Routing API
- **Nominatim** - Geocoding

## License

MIT
