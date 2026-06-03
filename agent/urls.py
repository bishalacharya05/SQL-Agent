from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/products", views.create_product, name="create_product"),
    path("api/sales", views.create_sale, name="create_sale"),
    path("api/sql-agent", views.sql_agent, name="sql_agent"),
]
