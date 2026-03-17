# Ngrok Deployment Guide for Spot Stats

This guide will help you deploy Spot Stats via ngrok so it's accessible on the internet.

## Prerequisites

1. **Ngrok account**: Sign up at https://ngrok.com (free tier available)
2. **Spotify Developer App**: Created at https://developer.spotify.com/dashboard

## Step-by-Step Deployment

### 1. Start Ngrok

```bash
# Install ngrok if you haven't already:
# brew install ngrok  # macOS/Linux
# or download from https://ngrok.com/download

# Start ngrok on port 5000
ngrok http 5000
```

Ngrok will output a URL like: `https://abcd1234.ngrok-free.app`

**Copy this URL!** You'll need it.

### 2. Configure Spotify Dashboard

1. Go to https://developer.spotify.com/dashboard
2. Click on your app (or create one)
3. Click "Edit Settings"
4. Add a redirect URI: `https://YOUR-N GKROK-URL/callback`
   - Replace `YOUR-N GKROK-URL` with your actual ngrok URL **without** the trailing slash
   - Example: `https://abcd1234.ngrok-free.app/callback`
5. Click "Save"

### 3. Update Environment Variables

Edit the `.env` file:

```bash
# Get your Spotify OAuth credentials from Spotify Dashboard
SPOTIPY_CLIENT_ID=your_actual_client_id_here
SPOTIPY_CLIENT_SECRET=your_actual_client_secret_here

# Update this to match your ngrok URL (EXACTLY, including /callback)
SPOTIPY_REDIRECT_URI=https://abcd1234.ngrok-free.app/callback
```

### 4. Start the Application

```bash
# Using uv (recommended)
uv run python main.py

# OR using uvicorn directly
uvicorn main:app --host 0.0.0.0 --port 5000
```

**Important:** The app must be running on port 5000 for ngrok to forward traffic correctly.

### 5. Access Your App

Open your ngrok URL in a browser: `https://abcd1234.ngrok-free.app`

You should see the Spot Stats homepage!

## Important Notes

### Ngrok URL Changes on Free Tier

The free ngrok tier assigns **random URLs** that change every time you restart ngrok. This means:

- Every time you restart ngrok, get a new URL
- You must update both Spotify Dashboard AND `.env` file after each ngrok restart

### Permanent Ngrok Domain (Recommended for Testing)

For a consistent URL, use **ngrok with reserved domain** (requires paid plan):

1. Go to https://ngrok.com/products/domains
2. Reserve a custom subdomain or use your own domain
3. Use the same URL every time: `https://spotstats.yourname.ngrok.app`

### Ngrok with Your Own Domain (Best for Production)

For production deployment:

1. Buy a custom domain and DNS provider
2. Set up CNAME or A record pointing to ngrok
3. Configure SSL certificate in ngrok dashboard
4. Use `https://yourdomain.com/callback` consistently

### Alternative: Use ngrok Agent Tokens (No Config Changes)

ngrok now supports agent tokens that keep your URL consistent even on free tier with configuration file setup. See https://ngrok.com/docs/getting-started/agents/

## Troubleshooting

### "Redirect URI Mismatch" Error
- Ensure the URL in Spotify Dashboard **exactly matches** `.env` file
- Include `https://` prefix
- Include `/callback` suffix
- No trailing slashes

### OAuth Flow Fails After Ngrok Restart
- This is normal on free tier - get new ngrok URL
- Update Spotify Dashboard with new URL
- Update `.env` file with new URL
- Restart the app

### "Connection Refused" Error
- Verify ngrok is running: `curl http://localhost:4040/api/tunnels`
- Verify app is running on port 5000
- Check ngrok tunnel shows your app as ACTIVE

## Testing Checklist

After deployment, verify:

- [ ] Homepage loads at ngrok URL
- [ ] "Connect Spotify" button works
- [ ] Spotify OAuth redirect happens correctly
- [ ] Callback returns to homepage with token in URL
- [ ] Dashboard displays after authorization
- [ ] Data shows up (if you have listening history)

## Quick Reference

| Component | Value |
|-----------|-------|
| Ngrok Command | `ngrok http 5000` |
| App Port | `5000` |
| Spotify Callback URL | `https://YOUR-NGROK-URL/callback` |
| Access URL | `https://YOUR-NGROK-URL` |

## Next Steps for Production

For a real production deployment (not ngrok), consider:

1. **Heroku**: Simple PaaS deployment
2. **Vercel/Netlify**: Frontend + serverless functions
3. **Railway App**: Easy full-stack hosting
4. **AWS/GCP/Azure**: Full control, more setup required
