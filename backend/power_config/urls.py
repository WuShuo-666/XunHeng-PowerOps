from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from ops import api

router = DefaultRouter()
for name, view in [('stations', api.StationView), ('users', api.UserView), ('devices', api.DeviceView),
                   ('plans', api.PlanView), ('tasks', api.TaskView), ('sources', api.SourceView),
                   ('models', api.ModelView), ('rules', api.RuleView), ('alerts', api.AlertView),
                   ('orders', api.OrderView), ('audits', api.AuditView)]:
    router.register(name, view, basename=name)

urlpatterns = [path('api/health/', api.health), path('api/auth/login/', api.LoginView.as_view()),
               path('api/auth/refresh/', TokenRefreshView.as_view()), path('api/auth/logout/', api.logout),
               path('api/me/', api.me), path('api/people/', api.people), path('api/dashboard/', api.dashboard),
               path('api/export/', api.export_report), path('api/attachments/<str:kind>/<int:pk>/', api.attachments),
               path('api/attachment/<int:pk>/', api.download_attachment), path('api/', include(router.urls))]
