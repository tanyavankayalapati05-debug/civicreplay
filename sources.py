"""Allowlisted source adapters; no private addresses or coordinates requested."""
from dataclasses import dataclass
from pathlib import Path

from civicreplay import FIELDS, SOURCE, canonicalize


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    url: str
    database: str
    # Pairs of canonical field and native API field.
    mapping: tuple

    @property
    def id_field(self):
        return dict(self.mapping)["service_request_number"]

    @property
    def update_field(self):
        return dict(self.mapping)["update_date"]

    @property
    def fields(self):
        return tuple(native for _, native in self.mapping)

    def normalize(self, row):
        if not isinstance(row, dict):
            raise ValueError("Expected a source record object")
        return canonicalize({
            canonical: row.get(native) for canonical, native in self.mapping
        })

    def path(self, data_dir="data"):
        return Path(data_dir) / self.database


DALLAS = Source(
    "dallas", "Dallas", SOURCE, "civicreplay.sqlite",
    tuple((field, field) for field in FIELDS)
)

CHICAGO = Source(
    "chicago", "Chicago",
    "https://data.cityofchicago.org/resource/v6vf-nfxy.json",
    "chicago.sqlite",
    (
        ("service_request_number", "sr_number"),
        ("service_request_type", "sr_type"),
        ("department", "owner_department"),
        ("status", "status"),
        ("created_date", "created_date"),
        ("update_date", "last_modified_date"),
        ("closed_date", "closed_date"),
    )
)

SOURCES = {source.key: source for source in (DALLAS, CHICAGO)}
