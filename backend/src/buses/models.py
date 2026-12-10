from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)           # e.g. company name
    route_label: Mapped[str] = mapped_column(String(200))                # e.g. "Mirpur 12 - Motijheel"
    transport_type: Mapped[str] = mapped_column(String(20), default="bus")  # bus | metro (future)
    is_bidirectional: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="bus",
        order_by="RouteStop.sequence",
        cascade="all, delete-orphan",
    )


class RouteStop(Base):
    """One stop on one bus's route, in order. This table is the graph."""

    __tablename__ = "route_stops"
    __table_args__ = (UniqueConstraint("bus_id", "sequence", name="uq_bus_sequence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    bus_id: Mapped[int] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"), index=True)
    stop_id: Mapped[int] = mapped_column(ForeignKey("stops.id", ondelete="RESTRICT"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)                       # 1, 2, 3 ...
    distance_to_next_km: Mapped[float | None] = mapped_column(Float)    # None for the last stop

    bus: Mapped["Bus"] = relationship(back_populates="route_stops")
    stop: Mapped["Stop"] = relationship()