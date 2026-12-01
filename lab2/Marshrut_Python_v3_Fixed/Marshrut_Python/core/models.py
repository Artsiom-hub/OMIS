"""Сущности базовой объектной модели (рис. 4.1)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Contact:
    contactId: int
    fullName: str
    phone: str
    address: str


@dataclass
class LogisticsPoint:
    pointId: int
    name: str
    type: str
    address: str


@dataclass
class Status:
    statusId: int
    code: str
    displayName: str


@dataclass
class Permission:
    permissionId: int
    code: str
    description: str


@dataclass
class Role:
    roleId: int
    name: str


@dataclass
class Account:
    employeeId: int
    login: str
    passwordHash: str
    isActive: bool
    fullName: str = ''
    roleId: int = 0


@dataclass
class Parcel:
    parcelId: str
    trackingNumber: str
    createdAt: str
    weight: float
    characteristics: str
    senderId: int = 0
    recipientId: int = 0
    originPointId: int = 0
    destinationPointId: int = 0
    statusId: int = 0
    courierId: Optional[int] = None


@dataclass
class ParcelEvent:
    eventId: str
    occurredAt: str
    comment: str
    parcelId: str = ''
    pointId: int = 0
    statusId: int = 0
    employeeId: Optional[int] = None


@dataclass
class ParcelRegistrationRequest:
    senderName: str
    senderPhone: str
    senderAddress: str
    recipientName: str
    recipientPhone: str
    recipientAddress: str
    originPointId: int
    destinationPointId: int
    weight: float
    characteristics: str
