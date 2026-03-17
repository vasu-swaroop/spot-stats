#!/bin/bash
# Spot Stats Ngrok Deployment Script
# This script starts ngrok and the app for quick internet-accessible testing

set -e

echo "🚀 Spot Stats Ngrok Deployment"
echo "==============================="
echo ""

# Check if ngrok is installed
if ! command -v ngrok &> /dev/null; then
    echo "❌ Error: ngrok is not installed or not in PATH"
    echo ""
    echo "Install ngrok with:"
    echo "  macOS/Linux: brew install ngrok"
    echo "  Or download from: https://ngrok.com/download"
    exit 1
fi

# Check if Spotify credentials are configured
if ! grep -q "SPOTIPY_CLIENT_ID=e6fac25b75e94928978f29b63222516f" .env; then
    echo "⚠️  Warning: Default Spotify credentials may not work"
    echo "Please get your own credentials from https://developer.spotify.com/dashboard"
    echo ""
fi

# Start ngrok in background
echo "🌐 Starting ngrok..."
ngrok http 5000 > /tmp/ngrok.log 2>&1 &
NGROK_PID=$!

# Wait for ngrok to start
echo "⏳ Waiting for ngrok to initialize (this may take up to 30 seconds)..."
sleep 5

# Get the ngrok URL
if [ -f /tmp/ngrok.log ]; then
    NGROK_URL=$(grep "Forwarding" /tmp/ngrok.log | head -1 | sed -E 's/.*https:\/\/([^\s]+).*/https:\/\/\1/')

    if [ -z "$NGROK_URL" ]; then
        echo "❌ Error: Could not detect ngrok URL. Check the output above."
        exit 1
    fi

    echo ""
    echo "✅ Ngrok is running!"
    echo "📡 Your app URL: $NGROK_URL"
    echo ""

    # Display instructions
    echo "📝 IMPORTANT NEXT STEPS:"
    echo "========================"
    echo ""
    echo "1. Copy your ngrok URL (without the trailing slash): $NGROK_URL"
    echo ""
    echo "2. Go to Spotify Developer Dashboard:"
    echo "   https://developer.spotify.com/dashboard"
    echo ""
    echo "3. Edit your app settings and add this redirect URI:"
    echo "   ${NGROK_URL}/callback"
    echo ""
    echo "4. After adding the redirect URI, edit .env file:"
    echo "   - Find SPOTIPY_REDIRECT_URI"
    echo "   - Uncomment the ngrok line and update with your actual URL"
    echo "   OR use: sed -i '' 's|SPOTIPY_REDIRECT_URI=.*|SPOTIPY_REDIRECT_URI=${NGROK_URL}/callback|' .env"
    echo ""
    echo "5. Once configured, the app will be available at: $NGROK_URL"
    echo ""
    echo "👉 To see ngrok's web interface (for debugging): http://localhost:4040"
    echo ""

    # Keep ngrok running by waiting for it in background
    wait $NGROK_PID
else
    echo "❌ Error: Ngrok log file not created. Check that ngrok started successfully."
    exit 1
fi
