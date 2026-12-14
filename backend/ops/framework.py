from django.core.cache import caches
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework.pagination import PageNumberPagination
from rest_framework.throttling import UserRateThrottle
from rest_framework.response import Response


class Page(PageNumberPagination):
    page_size = 30
    page_size_query_param = 'page_size'
    max_page_size = 100


class UserThrottle(UserRateThrottle):
    cache = caches['throttle']


def exception_handler(exc, context):
    from rest_framework.views import exception_handler as default_handler
    if isinstance(exc, IntegrityError):
        return Response({'detail': '记录重复或状态冲突，请刷新后重试'}, status=409)
    if isinstance(exc, DjangoValidationError):
        return Response({'detail': exc.messages}, status=400)
    return default_handler(exc, context)
