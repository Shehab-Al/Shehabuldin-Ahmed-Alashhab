# Production server settings (Render reads PORT from the environment)
import os
bind = f"0.0.0.0:{os.environ.get('PORT', '5000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", 2))
threads = int(os.environ.get("THREADS", 8))
worker_class = "gthread"
timeout = 120
keepalive = 75          # longer than the load balancer's idle timeout → no connection resets
preload_app = False
accesslog = "-"
