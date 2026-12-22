from pydantic import BaseModel, Field
from typing import List, Optional


class GeocodeResolveRequest(BaseModel):
    """Forward geocoding: structured address parts (at least address or city required)."""

    address: Optional[str] = Field(default=None, max_length=500)
    city: Optional[str] = Field(default=None, max_length=200)
    country: Optional[str] = Field(default=None, max_length=200)


class GeocodeCandidate(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    display_name: str


class GeocodeResolveResponse(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    display_name: str
    source: str = "mapbox"
    alternatives: List[GeocodeCandidate] = Field(default_factory=list)
