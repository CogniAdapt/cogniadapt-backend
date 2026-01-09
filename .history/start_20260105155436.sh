#!/bin/bash
# Start script for Render deployment

echo "Starting CogniAdapt Backend..."
uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
