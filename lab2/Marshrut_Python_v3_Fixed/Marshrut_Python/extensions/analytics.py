"""Направление развития 3: Analytics and Delivery Forecasting (рис. 4.4).
Аналитика по фактическим данным, прогнозирование — демонстрационная модель.
"""
from abc import ABC,abstractmethod
from dataclasses import dataclass,field
from datetime import datetime,timedelta
from uuid import uuid4
from core.infrastructure import ExtensionModule


@dataclass
class DeliveryMetric:
    name:str
    value:float
    unit:str


@dataclass
class DeliveryReport:
    reportId:str
    period:str
    createdAt:str
    metrics:list[DeliveryMetric]=field(default_factory=list)


@dataclass
class DeliveryForecast:
    forecastId:str
    predictedAt:str
    expectedAt:str
    confidence:float
    parcelId:str


class DeliveryForecastModel(ABC):
    @abstractmethod
    def estimateDeliveryTime(self,parcel,events):pass


class HistoricalDataModel(DeliveryForecastModel):
    """Прототип стратегии оценки: 48 часов, без претензии на точный прогноз."""
    def estimateDeliveryTime(self,parcel,events):
        return datetime.fromisoformat(parcel['created_at'])+timedelta(days=2)


class AnalyticsService:
    def __init__(self,parcelRepository,eventRepository,model):
        self.parcels,self.events,self.model=parcelRepository,eventRepository,model
    def generateReport(self,period=None):
        period=period or ('','')
        start,end=period if isinstance(period,(list,tuple)) else ('','')
        selected=[p for p in self.parcels.list() if (not start or p['created_at'][:10]>=start) and (not end or p['created_at'][:10]<=end)]
        metrics=[DeliveryMetric('Создано отправлений',float(len(selected)),'шт.'),
                 DeliveryMetric('Доставлено',float(sum(p['status']=='Доставлена' for p in selected)),'шт.')]
        return DeliveryReport(str(uuid4()),f'{start} — {end}',datetime.now().isoformat(timespec='seconds'),metrics)
    def forecastDeliveryTime(self,parcel,events):
        expected=self.model.estimateDeliveryTime(parcel,events)
        return DeliveryForecast(str(uuid4()),datetime.now().isoformat(timespec='seconds'),expected.isoformat(),0.0,parcel['id'])


class AnalyticsController:
    def __init__(self,service):self.service=service
    def requestReport(self,period=None):return self.service.generateReport(period)
    def requestForecast(self,parcelId):
        parcel=self.service.parcels.findById(parcelId)
        if not parcel:return None
        return self.service.forecastDeliveryTime(parcel,self.service.events.getHistory(parcelId))


class ReportsAndForecastsScreen:
    def __init__(self,controller):self.controller=controller
    def openReport(self,period):return self.controller.requestReport(period)
    def requestForecast(self,parcelId):return self.controller.requestForecast(parcelId)


class AnalyticsModule(ExtensionModule):
    def __init__(self,parcels,events):self.parcels,self.events=parcels,events
    def initialize(self,registry,eventBus):
        self.controller=AnalyticsController(AnalyticsService(self.parcels,self.events,HistoricalDataModel()))
        self.screen=ReportsAndForecastsScreen(self.controller)
        registry.registerCommand('analytics.report',self.controller.requestReport)
        registry.registerCommand('analytics.forecast',self.controller.requestForecast)
