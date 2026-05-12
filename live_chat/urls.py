from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('chat/', include('chat.urls')),
    path('firebase-messaging-sw.js', serve, {
        'path': 'firebase-messaging-sw.js',
        'document_root': settings.BASE_DIR / 'static',
    }),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
