from workers import wsgi

from app import app

# Cloudflare Python Workers exposes the Flask WSGI application
# through the Workers runtime.
Default = wsgi.entrypoint(app)
