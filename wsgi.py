"""Entry point of the published site: gunicorn wsgi:app

Azure's start script cannot parse a command with parentheses, so
gunicorn cannot be given 'app:create_app()' there.
"""

from app import create_app

app = create_app()
