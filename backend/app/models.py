"""SQLAlchemy 2.x models for the future MySQL persistence layer."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text, text
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative metadata base; schema changes will be versioned separately."""


class ServerRecord(Base):
    __tablename__ = "servers"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    _timestamp_type = DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    host: Mapped[str] = mapped_column(String(45), nullable=False, unique=True)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    operating_system: Mapped[str] = mapped_column(String(160), nullable=False)
    cpu_model: Mapped[str] = mapped_column(String(160), nullable=False)
    cpu_cores: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(_timestamp_type, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(_timestamp_type, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    uptime: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[list] = mapped_column(JSON, nullable=False)
    cpu_percent: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    memory_used_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    memory_total_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    disk_used_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    disk_total_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    network_upload_mb_s: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    network_download_mb_s: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    metrics_collected_at: Mapped[datetime] = mapped_column(_timestamp_type, nullable=False)

    history: Mapped[list["MonitoringHistoryRecord"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )


class AppMetadataRecord(Base):
    __tablename__ = "app_metadata"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class MonitoringHistoryRecord(Base):
    __tablename__ = "monitoring_history"

    _timestamp_type = DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False
    )
    sampled_at: Mapped[datetime] = mapped_column(_timestamp_type, nullable=False)
    cpu_percent: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    memory_used_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    memory_total_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    disk_used_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    disk_total_gb: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    network_upload_mb_s: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    network_download_mb_s: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="agent")

    server: Mapped[Optional[ServerRecord]] = relationship(back_populates="history")

    __table_args__ = (
        Index("ix_monitoring_history_server_sampled", "server_id", "sampled_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )


class UserRecord(Base):
    __tablename__ = "users"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    _timestamp_type = DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="viewer")
    created_at: Mapped[datetime] = mapped_column(_timestamp_type, nullable=False)
