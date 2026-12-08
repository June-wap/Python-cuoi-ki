"""GD3 additive metadata; 11 bảng/Base GD1–GD2 không đổi."""
from sqlalchemy import Column, BigInteger, Integer, Identity, FetchedValue, MetaData, ForeignKey, UniqueConstraint, CheckConstraint, Index, text
from sqlalchemy.dialects.mssql import NVARCHAR, DATETIME2, ROWVERSION, BIT
from sqlalchemy.orm import DeclarativeBase, declared_attr
from src.models.entities import Event


class CatalogBase(DeclarativeBase):
    metadata = MetaData(naming_convention={"pk":"PK_%(table_name)s"})


class Stamp:
    CreatedAt = Column(DATETIME2(precision=3),nullable=False,server_default=text("SYSUTCDATETIME()"))
    UpdatedAt = Column(DATETIME2(precision=3),nullable=False,server_default=text("SYSUTCDATETIME()"))
    RowVersion = Column(ROWVERSION,nullable=False,server_default=FetchedValue(),server_onupdate=FetchedValue())

    @declared_attr.directive
    def __mapper_args__(cls):
        return {"version_id_col":cls.RowVersion,"version_id_generator":False}


class Category(Stamp,CatalogBase):
    __tablename__ = "Categories"
    CategoryId = Column(BigInteger,Identity(),primary_key=True)
    Name = Column(NVARCHAR(100),nullable=False)
    Description = Column(NVARCHAR(1000),nullable=True)
    IsActive = Column(BIT,nullable=False,server_default=text("1"))
    __table_args__ = (UniqueConstraint("Name",name="UQ_Categories_Name"),CheckConstraint("LEN(LTRIM(RTRIM(Name))) > 0",name="CK_Categories_Name"),{"schema":"dbo"})


class Venue(Stamp,CatalogBase):
    __tablename__ = "Venues"
    VenueId = Column(BigInteger,Identity(),primary_key=True)
    Name = Column(NVARCHAR(150),nullable=False)
    Address = Column(NVARCHAR(300),nullable=False)
    Capacity = Column(Integer,nullable=False)
    Description = Column(NVARCHAR(1000),nullable=True)
    IsActive = Column(BIT,nullable=False,server_default=text("1"))
    __table_args__ = (UniqueConstraint("Name",name="UQ_Venues_Name"),CheckConstraint("LEN(LTRIM(RTRIM(Name))) > 0",name="CK_Venues_Name"),
        CheckConstraint("Capacity > 0",name="CK_Venues_Capacity"),CheckConstraint("LEN(LTRIM(RTRIM(Address))) > 0",name="CK_Venues_Address"),{"schema":"dbo"})


class EventCatalogLink(Stamp,CatalogBase):
    __tablename__ = "EventCatalogLinks"
    EventCatalogLinkId = Column(BigInteger,Identity(),primary_key=True)
    EventId = Column(BigInteger,ForeignKey(Event.EventId,name="FK_EventCatalogLinks_Event"),nullable=False)
    CategoryId = Column(BigInteger,ForeignKey("dbo.Categories.CategoryId",name="FK_EventCatalogLinks_Category"),nullable=False)
    VenueId = Column(BigInteger,ForeignKey("dbo.Venues.VenueId",name="FK_EventCatalogLinks_Venue"),nullable=False)
    __table_args__ = (UniqueConstraint("EventId",name="UQ_EventCatalogLinks_Event"),Index("IX_EventCatalogLinks_Category","CategoryId","EventId"),
        Index("IX_EventCatalogLinks_Venue","VenueId","EventId"),{"schema":"dbo"})
