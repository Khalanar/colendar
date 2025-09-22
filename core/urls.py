from django.urls import path, include
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('settings/', views.settings_view, name='settings'),
    path('log/', views.log_index, name='log_index'),
    path('log/export', views.log_export_page, name='log_export_page'),
    path('log/import', views.log_import_page, name='log_import_page'),
    path('meal/track', views.meal_track_page, name='meal_track_page'),
    path('poop/track', views.poop_track_page, name='poop_track_page'),
    path('insights', views.insights_page, name='insights_page'),
    path('insights/stools', views.insights_page, name='insights_stools'),
    path('insights/v2', views.insights_v2_page, name='insights_v2_page'),
    path('insights/v3/', views.insights_v3_page, name='insights_v3_page'),

    # Event detail pages
    path('events/<int:event_id>/', views.event_detail_page, name='event_detail'),

    # API endpoints
    path('api/events', views.events_api, name='events_api'),
    path('api/events/<int:event_id>', views.event_detail, name='event_detail_api'),
    path('api/items', views.items_api, name='items_api'),
    path('api/items/<int:item_id>', views.item_detail, name='item_detail'),

    # Export/Import endpoints
    path('api/export/event/<int:event_id>', views.export_event, name='export_event'),
    path('api/import', views.import_data, name='import_data'),
    path('api/export/full-log', views.export_full_log, name='export_full_log'),
    path('api/import/full-log', views.import_full_log, name='import_full_log'),
    # Maintenance endpoint to strip date suffixes from item titles
    path('api/maintenance/strip-item-title-dates', views.strip_dates_from_item_titles, name='strip_item_title_dates'),

    # Logging APIs
    path('api/log/meals', views.meals_collection, name='meals_collection'),
    path('api/log/meals/<int:meal_id>', views.meal_detail, name='meal_detail'),
    path('api/log/feelings', views.feelings_collection, name='feelings_collection'),
    path('api/log/feelings/<int:feeling_id>', views.feeling_detail, name='feeling_detail'),
    path('api/log/feelings/bulk-delete', views.feelings_bulk_delete, name='feelings_bulk_delete'),
    path('api/log/stools', views.stools_collection, name='stools_collection'),
    path('api/log/stools/<int:stool_id>', views.stool_detail, name='stool_detail'),
    path('api/log/pills', views.pills_collection, name='pills_collection'),
    path('api/log/pills/<int:intake_id>', views.pill_detail, name='pill_detail'),
    path('api/log/summary', views.log_summary, name='log_summary'),
    path('api/log/parse-meal', views.parse_meal_text, name='parse_meal_text'),
    path('api/calendar/summary', views.calendar_summary_api, name='calendar_summary_api'),
    path('api/insights', views.insights_api, name='insights_api'),
    path('api/insights/v2', views.insights_v2_api, name='insights_v2_api'),
    path('api/insights/v3', views.insights_v3_api, name='insights_v3_api'),
    path('api/user/targets', views.user_targets_api, name='user_targets_api'),

    path('accounts/', include('allauth.urls')),
]
