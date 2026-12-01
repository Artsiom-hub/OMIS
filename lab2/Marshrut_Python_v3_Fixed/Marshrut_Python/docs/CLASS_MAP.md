# Соответствие объектной модели исходному коду

## Базовая диаграмма классов — рисунок 4.1

| Пакет | Классы из диаграммы | Файл |
|---|---|---|
| Main/Infrastructure | `Application`, `DependencyContainer`, `ExtensionRegistry`, `ExtensionModule`, `EventBus`, `EventHandler`, `Command` | `core/infrastructure.py` |
| UI | `ParcelRegistrationForm`, `ParcelTrackingScreen`, `ParcelOperationsScreen`, `AccessManagementScreen` | `core/ui.py` |
| Request model | `ParcelRegistrationRequest` | `core/models.py` |
| Controllers | `ParcelRegistrationController`, `ParcelTrackingController`, `ParcelOperationsController`, `AccessController` | `core/controllers.py` |
| Repositories/services | `TrackingNumberGenerator`, `ContactRepository`, `PointRepository`, `ParcelRepository`, `EventRepository`, `AccountRepository` | `core/controllers.py`, `core/repositories.py` |
| Domain | `Parcel`, `Contact`, `LogisticsPoint`, `Status`, `ParcelEvent`, `Account`, `Role`, `Permission` | `core/models.py` |

В Python имена классов и основных методов сохранены в английской форме по UML. Для запросов веб-интерфейса используются соответствующие методы контроллеров, а отображение реализовано в `static/app.js`.

## Три направления развития

| Расширение | Классы из соответствующей диаграммы | Файл |
|---|---|---|
| Уведомления (4.2) | `NotificationModule`, `NotificationService`, `NotificationChannel`, `SMSChannel`, `Notification`, `DeliveryResult` | `extensions/notifications.py` |
| Маршруты (4.3) | `RoutePlanningModule`, `RoutePlanningScreen`, `RoutePlanningController`, `RoutePlanningService`, `MapProvider`, `MapAPIAdapter`, `VehicleRepository`, `Vehicle`, `RouteRepository`, `DeliveryRoute`, `RouteStop` | `extensions/routes.py` |
| Аналитика (4.4) | `AnalyticsModule`, `ReportsAndForecastsScreen`, `AnalyticsController`, `AnalyticsService`, `HistoricalDataModel`, `DeliveryForecastModel`, `DeliveryMetric`, `DeliveryReport`, `DeliveryForecast` | `extensions/analytics.py` |

Все расширения реализуют `ExtensionModule`, регистрируются при создании контейнера зависимостей. `NotificationService` подписывается на события `EventBus`.

## Дополнительно

Добавлены технические компоненты: `Database` для SQLite, `Handler` для API и HTML/CSS/JavaScript для отображения пиксельного интерфейса. Временная БД хранится отдельно от классов данных, как предполагают репозитории.
