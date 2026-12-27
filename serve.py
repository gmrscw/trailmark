"""Production-style server (used for load tests): python serve.py"""
from waitress import serve

from app import create_app

if __name__ == "__main__":
    app = create_app()
    print("Serving on http://127.0.0.1:5000")
    serve(app, host="127.0.0.1", port=5000, threads=8)
