"""Production entry point: gunicorn wsgi:app"""
from aicms.app import create_app
app = create_app()
