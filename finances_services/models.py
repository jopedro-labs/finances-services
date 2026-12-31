"""Domain models and structured data schemas for the finances-services repository.

Provides immutable, slot-optimized dataclasses supporting safe parsing,
serialization, and market data representation.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


class DictAccessMixin:
    """Mixin providing dictionary-like item access (__getitem__) to dataclasses."""

    __slots__ = ()

    def __getitem__(self, key: str) -> Any:
        """Return the attribute value corresponding to ``key``."""
        return getattr(self, key)


def _get_float(data: Mapping[str, Any], key: str, default: float | None = None) -> float | None:
    """Safely extract a finite float from ``data[key]``, returning ``default`` on failure."""
    val: Any = data.get(key)
    if val is None or val == "" or isinstance(val, bool):
        return default
    try:
        parsed: float = float(val)
    except ValueError, TypeError:
        return default
    if not math.isfinite(parsed):
        return default
    return parsed


def _get_int(data: Mapping[str, Any], key: str, default: int | None = None) -> int | None:
    """Safely extract an integer from ``data[key]``, returning ``default`` on failure."""
    val: Any = data.get(key)
    if val is None or val == "" or isinstance(val, bool):
        return default
    try:
        parsed: float = float(val)
    except ValueError, TypeError:
        return default
    if not math.isfinite(parsed):
        return default
    return int(parsed)


def _get_str(data: Mapping[str, Any], key: str, default: str | None = None) -> str | None:
    """Safely extract a stripped non-empty string from ``data[key]``."""
    val: Any = data.get(key)
    if val is None or val == "":
        return default
    return str(val).strip() or default


def _extract_dict_list(data: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    """Validate and return a list of dictionary items for ``key`` in ``data``."""
    raw: Any = data.get(key)
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)):
        raise ValueError(f"[models] Property '{key}' must be a list of objects.")
    return [item for item in raw if isinstance(item, dict)]


@dataclass(frozen=True, slots=True)
class Quotation(DictAccessMixin):
    """Represents a market quotation and pricing details for a ticker at a point in time."""

    price: float
    currency: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    native_price: float | None = None
    native_currency: str | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.price) or self.price < 0.0:
            raise ValueError(
                f"[models] Quotation price must be non-negative and finite, got {self.price}"
            )
        if self.native_price is not None and (
            not math.isfinite(self.native_price) or self.native_price < 0.0
        ):
            raise ValueError(
                f"[models] Quotation native_price must be non-negative and finite, "
                f"got {self.native_price}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Quotation:
        """Deserialize a ``Quotation`` from a mapping.

        Args:
            data: Mapping containing ``price``, ``currency``, and optional ``timestamp``,
                ``native_price``, and ``native_currency``.

        Returns:
            A validated ``Quotation`` instance.

        Raises:
            KeyError: If mandatory key ``price`` is absent.
            ValueError: If mandatory fields are invalid or fail domain invariants.
        """
        currency: str | None = _get_str(data, "currency")
        if not currency:
            raise ValueError("[models] Quotation missing mandatory property 'currency'.")
        if "price" not in data:
            raise KeyError("[models] Quotation missing mandatory key 'price'.")

        raw_price: float | None = _get_float(data, "price")
        if raw_price is None:
            raise ValueError("[models] Quotation price must be a valid finite float.")

        raw_ts: Any = data.get("timestamp")
        timestamp: datetime
        if raw_ts is None or raw_ts == "":
            timestamp = datetime.now(UTC)
        elif isinstance(raw_ts, datetime):
            timestamp = raw_ts
        elif isinstance(raw_ts, str):
            try:
                timestamp = datetime.fromisoformat(raw_ts)
            except ValueError as exc:
                raise ValueError(f"[models] Invalid timestamp '{raw_ts}': {exc}") from exc
        else:
            raise ValueError(f"[models] Invalid timestamp type: {type(raw_ts).__name__}")

        return cls(
            price=raw_price,
            currency=currency,
            timestamp=timestamp,
            native_price=_get_float(data, "native_price"),
            native_currency=_get_str(data, "native_currency"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize this quotation to a JSON-compatible dictionary."""
        return {
            "price": self.price,
            "currency": self.currency,
            "timestamp": self.timestamp.isoformat(),
            "native_price": self.native_price,
            "native_currency": self.native_currency,
        }


@dataclass(frozen=True, slots=True)
class Holding(DictAccessMixin):
    """Represents an individual stock or asset holding within an ETF."""

    name: str
    isin: str
    weight_pct: float
    just_etf_ticker: str | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.weight_pct) or not (0.0 <= self.weight_pct <= 100.0):
            raise ValueError(
                f"[models] Holding weight_pct must be between 0.0 and 100.0, got {self.weight_pct}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Holding:
        """Deserialize a ``Holding`` from a mapping."""
        isin: str | None = _get_str(data, "isin")
        if not isin:
            raise ValueError("[models] Holding missing mandatory property 'isin'.")
        name: str | None = _get_str(data, "name")
        if not name:
            raise ValueError("[models] Holding missing mandatory property 'name'.")
        if "weight_pct" not in data:
            raise KeyError("[models] Holding missing mandatory key 'weight_pct'.")

        raw_weight: float | None = _get_float(data, "weight_pct")
        if raw_weight is None:
            raise ValueError("[models] Holding weight_pct must be a valid float.")

        return cls(
            name=name,
            isin=isin,
            weight_pct=raw_weight,
            just_etf_ticker=_get_str(data, "just_etf_ticker") or _get_str(data, "just_etf"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize this holding to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SectorExposure(DictAccessMixin):
    """Represents sector breakdown weight within an ETF."""

    sector_name: str
    weight_pct: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.weight_pct) or not (0.0 <= self.weight_pct <= 100.0):
            raise ValueError(
                f"[models] SectorExposure weight_pct must be between 0.0 and 100.0, "
                f"got {self.weight_pct}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SectorExposure:
        """Deserialize a ``SectorExposure`` from a mapping."""
        sector_name: str | None = _get_str(data, "sector_name")
        if not sector_name:
            raise ValueError("[models] Sector exposure missing mandatory property 'sector_name'.")
        if "weight_pct" not in data:
            raise KeyError("[models] Sector exposure missing mandatory key 'weight_pct'.")

        raw_weight: float | None = _get_float(data, "weight_pct")
        if raw_weight is None:
            raise ValueError("[models] SectorExposure weight_pct must be a valid float.")

        return cls(
            sector_name=sector_name,
            weight_pct=raw_weight,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize this sector exposure to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CountryExposure(DictAccessMixin):
    """Represents country breakdown weight within an ETF."""

    country_name: str
    weight_pct: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.weight_pct) or not (0.0 <= self.weight_pct <= 100.0):
            raise ValueError(
                f"[models] CountryExposure weight_pct must be between 0.0 and 100.0, "
                f"got {self.weight_pct}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CountryExposure:
        """Deserialize a ``CountryExposure`` from a mapping."""
        country_name: str | None = _get_str(data, "country_name")
        if not country_name:
            raise ValueError("[models] Country exposure missing mandatory property 'country_name'.")
        if "weight_pct" not in data:
            raise KeyError("[models] Country exposure missing mandatory key 'weight_pct'.")

        raw_weight: float | None = _get_float(data, "weight_pct")
        if raw_weight is None:
            raise ValueError("[models] CountryExposure weight_pct must be a valid float.")

        return cls(
            country_name=country_name,
            weight_pct=raw_weight,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize this country exposure to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ETFMarketData(DictAccessMixin):
    """Market data for an ETF fetched from market and fund sources."""

    price: float | None = None
    native_currency: str | None = None
    just_etf_ticker: str | None = None
    nav_price: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    fifty_two_week_change_pct: float | None = None
    fifty_day_average: float | None = None
    two_hundred_day_average: float | None = None
    average_volume: int | None = None

    def __post_init__(self) -> None:
        if self.price is not None and (not math.isfinite(self.price) or self.price < 0.0):
            raise ValueError(
                f"[models] ETFMarketData price must be non-negative and finite, got {self.price}"
            )
        if self.nav_price is not None and (
            not math.isfinite(self.nav_price) or self.nav_price < 0.0
        ):
            raise ValueError(
                f"[models] ETFMarketData nav_price must be non-negative and finite, "
                f"got {self.nav_price}"
            )
        if self.average_volume is not None and self.average_volume < 0:
            raise ValueError(
                f"[models] ETFMarketData average_volume must be non-negative, "
                f"got {self.average_volume}"
            )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ETFMarketData:
        """Deserialize ``ETFMarketData`` from a mapping, supporting round-trip keys."""
        return cls(
            price=_get_float(data, "price"),
            native_currency=_get_str(data, "native_currency") or _get_str(data, "currency"),
            just_etf_ticker=_get_str(data, "just_etf_ticker") or _get_str(data, "just_etf"),
            nav_price=_get_float(data, "nav_price"),
            fifty_two_week_high=_get_float(data, "fifty_two_week_high"),
            fifty_two_week_low=_get_float(data, "fifty_two_week_low"),
            fifty_two_week_change_pct=_get_float(data, "fifty_two_week_change_pct"),
            fifty_day_average=_get_float(data, "fifty_day_average"),
            two_hundred_day_average=_get_float(data, "two_hundred_day_average"),
            average_volume=_get_int(data, "average_volume"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize this ETF market data instance to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class StockDetails(DictAccessMixin):
    """Fundamental metrics and valuation ratios for a stock ticker."""

    market_cap: float | None = None
    pe_ratio: float | None = None
    forward_pe: float | None = None
    dividend_yield_pct: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    fifty_two_week_change_pct: float | None = None
    fifty_day_average: float | None = None
    two_hundred_day_average: float | None = None
    average_volume: int | None = None
    sector: str | None = None
    industry: str | None = None
    country: str | None = None
    price_to_book: float | None = None
    peg_ratio: float | None = None
    beta: float | None = None
    profit_margins_pct: float | None = None
    gross_margins_pct: float | None = None
    operating_margins_pct: float | None = None
    revenue_growth_pct: float | None = None
    earnings_growth_pct: float | None = None
    return_on_equity_pct: float | None = None
    return_on_assets_pct: float | None = None
    total_debt_to_equity: float | None = None
    free_cashflow: float | None = None
    short_ratio: float | None = None
    target_mean_price: float | None = None
    target_high_price: float | None = None
    target_low_price: float | None = None
    number_of_analyst_opinions: int | None = None
    recommendation_key: str | None = None
    eps_trailing_ttm: float | None = None
    eps_forward: float | None = None
    currency: str | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StockDetails:
        """Deserialize ``StockDetails`` from a mapping."""
        return cls(
            market_cap=_get_float(data, "market_cap"),
            pe_ratio=_get_float(data, "pe_ratio"),
            forward_pe=_get_float(data, "forward_pe"),
            dividend_yield_pct=_get_float(data, "dividend_yield_pct"),
            fifty_two_week_high=_get_float(data, "fifty_two_week_high"),
            fifty_two_week_low=_get_float(data, "fifty_two_week_low"),
            fifty_two_week_change_pct=_get_float(data, "fifty_two_week_change_pct"),
            fifty_day_average=_get_float(data, "fifty_day_average"),
            two_hundred_day_average=_get_float(data, "two_hundred_day_average"),
            average_volume=_get_int(data, "average_volume"),
            sector=_get_str(data, "sector"),
            industry=_get_str(data, "industry"),
            country=_get_str(data, "country"),
            price_to_book=_get_float(data, "price_to_book"),
            peg_ratio=_get_float(data, "peg_ratio"),
            beta=_get_float(data, "beta"),
            profit_margins_pct=_get_float(data, "profit_margins_pct"),
            gross_margins_pct=_get_float(data, "gross_margins_pct"),
            operating_margins_pct=_get_float(data, "operating_margins_pct"),
            revenue_growth_pct=_get_float(data, "revenue_growth_pct"),
            earnings_growth_pct=_get_float(data, "earnings_growth_pct"),
            return_on_equity_pct=_get_float(data, "return_on_equity_pct"),
            return_on_assets_pct=_get_float(data, "return_on_assets_pct"),
            total_debt_to_equity=_get_float(data, "total_debt_to_equity"),
            free_cashflow=_get_float(data, "free_cashflow"),
            short_ratio=_get_float(data, "short_ratio"),
            target_mean_price=_get_float(data, "target_mean_price"),
            target_high_price=_get_float(data, "target_high_price"),
            target_low_price=_get_float(data, "target_low_price"),
            number_of_analyst_opinions=_get_int(data, "number_of_analyst_opinions"),
            recommendation_key=_get_str(data, "recommendation_key"),
            eps_trailing_ttm=_get_float(data, "eps_trailing_ttm"),
            eps_forward=_get_float(data, "eps_forward"),
            currency=_get_str(data, "currency"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize these stock details to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ETFDetails(DictAccessMixin):
    """Consolidates ETF holdings, sector exposure, country exposure, and fund metadata."""

    holdings: list[Holding]
    sector_breakdown: list[SectorExposure]
    country_breakdown: list[CountryExposure]
    ter_pct: float | None = None
    inception_date: str | None = None
    fund_size_eur_m: float | None = None
    holdings_count: int | None = None
    replication: str | None = None
    distribution_policy: str | None = None
    index_name: str | None = None
    fund_currency: str | None = None
    volatility_1y_pct: float | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ETFDetails:
        """Deserialize ``ETFDetails`` from a mapping, validating collection types."""
        return cls(
            holdings=[Holding.from_dict(item) for item in _extract_dict_list(data, "holdings")],
            sector_breakdown=[
                SectorExposure.from_dict(item)
                for item in _extract_dict_list(data, "sector_breakdown")
            ],
            country_breakdown=[
                CountryExposure.from_dict(item)
                for item in _extract_dict_list(data, "country_breakdown")
            ],
            ter_pct=_get_float(data, "ter_pct"),
            inception_date=_get_str(data, "inception_date"),
            fund_size_eur_m=_get_float(data, "fund_size_eur_m"),
            holdings_count=_get_int(data, "holdings_count"),
            replication=_get_str(data, "replication"),
            distribution_policy=_get_str(data, "distribution_policy"),
            index_name=_get_str(data, "index_name"),
            fund_currency=_get_str(data, "fund_currency"),
            volatility_1y_pct=_get_float(data, "volatility_1y_pct"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize these ETF details to a dictionary."""
        return asdict(self)
