from django.db import models


class FuelStation(models.Model):
    opis_id = models.IntegerField(unique=True, db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.IntegerField(null=True, blank=True)
    retail_price = models.DecimalField(max_digits=6, decimal_places=3)
    highway = models.CharField(max_length=50, null=True, blank=True, db_index=True)
    
    # Coordinates for spatial queries
    latitude = models.FloatField(null=True, blank=True, db_index=True)
    longitude = models.FloatField(null=True, blank=True, db_index=True)
    is_geocoded = models.BooleanField(default=False, db_index=True)
    
    class Meta:
        db_table = 'fuel_stations'
        indexes = [
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['state', 'retail_price']),
        ]
    
    def __str__(self):
        return f"{self.name} - {self.city}, {self.state} (${self.retail_price})"
