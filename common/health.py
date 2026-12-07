from django.db import DatabaseError, connection
from django.http import HttpResponse
from django.views.decorators.http import require_safe


@require_safe
def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        status, body = 503, 'unavailable'
    else:
        status, body = 200, 'ok'
    return HttpResponse(body, status=status, content_type='text/plain', headers={'Cache-Control': 'no-store'})
