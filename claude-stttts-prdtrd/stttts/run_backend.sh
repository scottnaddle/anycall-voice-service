#!/bin/bash

# Anycall Voice Processing Backend Startup Script
# This script starts the backend server with mock services for development

set -e

echo "🚀 Starting Anycall Voice Processing Backend..."

# Check if we're in the correct directory
if [ ! -f "api/requirements.txt" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    exit 1
fi

# Navigate to API directory
cd api

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: Python 3 is not installed"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📚 Installing dependencies..."
pip install -r requirements.txt

# Create necessary directories
echo "📁 Creating necessary directories..."
mkdir -p config
mkdir -p logs

# Create mock Firebase service account file
if [ ! -f "config/firebase-service-account.json" ]; then
    echo "🔐 Creating mock Firebase service account file..."
    cat > config/firebase-service-account.json << EOF
{
  "type": "service_account",
  "project_id": "anycall-dev-test",
  "private_key_id": "mock_key_id",
  "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC5V7VY...\n-----END PRIVATE KEY-----\n",
  "client_email": "firebase-adminsdk-xxxxx@anycall-dev-test.iam.gserviceaccount.com",
  "client_id": "123456789012345678901",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
  "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/firebase-adminsdk-xxxxx%40anycall-dev-test.iam.gserviceaccount.com"
}
EOF
fi

# Check environment variables
echo "🔍 Checking environment configuration..."
if [ ! -f ".env" ]; then
    echo "❌ Error: .env file not found. Please copy .env.example and configure it."
    exit 1
fi

# Show mock mode status
if grep -q "USE_MOCK_SERVICES=true" .env; then
    echo "✅ Mock services enabled - No API keys required"
else
    echo "⚠️  Mock services disabled - Real API keys required"
fi

# Start the server
echo "🌐 Starting FastAPI server..."
echo "📍 Server will be available at: http://localhost:8000"
echo "📖 API Documentation: http://localhost:8000/docs"
echo "🏥 Health Check: http://localhost:8000/api/v1/health"

# Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"

# Run the server
python -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

echo "✅ Server stopped"