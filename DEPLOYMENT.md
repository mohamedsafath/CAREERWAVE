# Deploying CAREERWAVE to Render

This project can be deployed on Render for free using the Python web service plan.

## What is already set up
- `render.yaml` is configured for a Render web service
- `requirements.txt` at the repo root installs app dependencies
- `CW.api.app:app` is the WSGI entrypoint
- `.gitignore` now ignores `.env` and `.env.*`
- `.env.example` is provided as a safe template

## Render service configuration
1. Push this repository to GitHub.
2. In Render, create a new **Web Service**.
3. Connect your GitHub account and select this repository.
4. Use these settings:
   - **Environment**: Python
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn --bind 0.0.0.0:$PORT CW.api.app:app`

## Environment variables
Set the following secret in Render's dashboard under **Environment**:
- `GROQ_API_KEY`

Do not add secret values to the repository.

## Local development
1. Copy `.env.example` to `.env`
2. Add your secret keys in `.env`

Example:
```bash
cp .env.example .env
```

## Notes
- Render provides its own `$PORT`, so the app is already configured to use it.
- The `render.yaml` file is safe to commit because it does not include secrets.
- Keep `.env` local only and do not push it to GitHub.
