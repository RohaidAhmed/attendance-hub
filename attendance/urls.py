from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("punches/<int:punch_id>/edit/", views.request_edit, name="request_edit"),
    path("requests/", views.inbox, name="inbox"),
    path("requests/<int:pk>/<str:action>/", views.act, name="act"),
    path("sync/", views.sync, name="sync"),
    path("export/", views.export, name="export"),
    path("leaves/", views.leaves, name="leaves"),
    path("leaves/<int:pk>/delete/", views.delete_leave, name="delete_leave"),
    path("punches/add/", views.request_missing, name="request_missing"),
]
