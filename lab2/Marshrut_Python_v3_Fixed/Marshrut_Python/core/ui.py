"""Классы <<UI>> с действиями из базовой диаграммы классов.
Визуализация реализована в static/app.js; обработчики вызывают HTTP API.
"""


class ParcelRegistrationForm:
    def __init__(self,controller):self.controller=controller
    def send(self,data,employeeId):return self.controller.registerParcel(data,employeeId)


class ParcelTrackingScreen:
    def __init__(self,controller):self.controller=controller
    def trackParcel(self,trackingNumber):return self.controller.track(trackingNumber)


class ParcelOperationsScreen:
    def __init__(self,controller):self.controller=controller
    def recordMovement(self,parcelId,pointId,statusId,employeeId,comment=''):
        return self.controller.recordMovement(parcelId,pointId,statusId,employeeId,comment)
    def assignCourier(self,parcelId,employeeId,courierId,pointId):
        return self.controller.assignCourier(parcelId,employeeId,courierId,pointId)
    def confirmDelivery(self,parcelId,employeeId,pointId):
        return self.controller.confirmDelivery(parcelId,employeeId,pointId)


class AccessManagementScreen:
    def __init__(self,controller):self.controller=controller
    def createAccount(self,login,password,name,roleId):return self.controller.createAccount(login,password,name,roleId)
    def assignRole(self,employeeId,roleId):return self.controller.assignRole(employeeId,roleId)
    def updatePermissions(self,roleId,permissions):return self.controller.updatePermissions(roleId,permissions)
