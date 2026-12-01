"""Направление развития 2: Map and Route Planning (рис. 4.3).
Структура классов соответствует диаграмме. Внешний картографический сервис
в рамках лабораторного прототипа не подключён, поэтому маршруты условные.
"""
from abc import ABC,abstractmethod
from dataclasses import dataclass,field
from datetime import datetime
from uuid import uuid4
from core.infrastructure import ExtensionModule


@dataclass
class Vehicle:
    vehicleId:str
    type:str
    capacity:float
    registrationNumber:str


@dataclass
class RouteStop:
    sequence:int
    plannedArrival:str
    visitedAt:str|None
    pointId:int
    parcelId:str


@dataclass
class DeliveryRoute:
    routeId:str
    plannedAt:str
    status:str
    courierId:int
    vehicleId:str
    stops:list[RouteStop]=field(default_factory=list)


class MapProvider(ABC):
    """Интерфейс внешнего картографического провайдера."""
    @abstractmethod
    def getDistanceMatrix(self,points):pass
    @abstractmethod
    def buildPath(self,points):pass


class MapAPIAdapter(MapProvider):
    """Адаптер-заглушка — реальные расстояния не выдумываются."""
    def getDistanceMatrix(self,points):
        return None
    def buildPath(self,points):
        return [p['id'] for p in points]


class VehicleRepository:
    def __init__(self):self.vehicles={'VEH-01':Vehicle('VEH-01','Фургон',500,'0001 AA-7')}
    def findAvailable(self,period=None):return list(self.vehicles.values())
    def find(self,vehicleId):return self.vehicles.get(vehicleId)


class RouteRepository:
    def __init__(self):self.routes=[]
    def save(self,route):self.routes.append(route);return route


class RoutePlanningService:
    def __init__(self,parcelRepository,pointRepository,vehicleRepository,routeRepository,mapProvider):
        self.parcels=parcelRepository;self.points=pointRepository;self.vehicles=vehicleRepository
        self.routes=routeRepository;self.maps=mapProvider
    def buildRoute(self,points,vehicle,courierId=0,parcelIds=()):
        if not vehicle:raise ValueError('Транспорт не найден')
        for point in points:
            if not point:raise ValueError('Неизвестный пункт')
        ordered=self.maps.buildPath(points)
        # Время прибытия остаётся незаполненным: данных о дистанциях нет.
        stops=[RouteStop(i+1,'',None,pid,parcelIds[i] if i<len(parcelIds) else '') for i,pid in enumerate(ordered)]
        route=DeliveryRoute(str(uuid4()),datetime.now().isoformat(timespec='seconds'),'Планируется',courierId,vehicle.vehicleId,stops)
        return self.routes.save(route)


class RoutePlanningController:
    def __init__(self,service):self.service=service
    def requestRoute(self,courierId,vehicleId,parcelIds):
        vehicle=self.service.vehicles.find(vehicleId)
        if not vehicle:raise ValueError('Транспорт не найден')
        parcels=[self.service.parcels.findById(pid) for pid in parcelIds]
        if any(p is None for p in parcels):raise ValueError('Одна из посылок не найдена')
        pointids=list(dict.fromkeys(p['destination_id'] for p in parcels))
        points=[self.service.points.find(x) for x in pointids]
        return self.service.buildRoute(points,vehicle,courierId,parcelIds)


class RoutePlanningScreen:
    """<<boundary>>. Интерфейс расширения подготовлен для будущего использования."""
    def __init__(self,controller):self.controller=controller
    def planRoute(self,courierId,vehicleId,parcelIds):
        return self.controller.requestRoute(courierId,vehicleId,parcelIds)


class RoutePlanningModule(ExtensionModule):
    def __init__(self,parcels,points):self.parcels,self.points=parcels,points
    def initialize(self,registry,eventBus):
        self.controller=RoutePlanningController(RoutePlanningService(
            self.parcels,self.points,VehicleRepository(),RouteRepository(),MapAPIAdapter()))
        self.screen=RoutePlanningScreen(self.controller)
        registry.registerCommand('routes.plan',self.controller.requestRoute)
