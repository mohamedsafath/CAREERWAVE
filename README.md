# CAREERWAVE

CAREERWAVE is a career guidance and counseling platform built with Python and Flask. It provides student profile-based career recommendations, AI-powered resume enhancement, career mindmaps, and career counseling endpoints.

## Project structure

- `CAREERWAVEE/CW/api/` - main Flask backend application
- `CAREERWAVEE/CW/requirements.txt` - app dependency list
- `render.yaml` - Render deployment configuration
- `requirements.txt` - root dependency manifest for Render and local install
- `.gitignore` - ignores local env, virtual environments, and generated files
- `.env.example` - template for required secrets
- `DEPLOYMENT.md` - Render deployment guide

## Key features

- Career recommendation endpoints
- Dynamic AI recommendations via Groq
- Student profile analysis and resume enhancement
- Career mindmap generation
- PDF report generation support

## Local setup

1. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy the environment example:
   ```bash
   cp .env.example .env
   ```
4. Add your secret values to `.env`.
5. Run the app:
   ```bash
   cd CAREERWAVEE/CW/api
   python app.py
   ```
6. Open the app at:
   ```
   http://localhost:5050
   ```

## Render deployment

This project includes a `render.yaml` configured for Render's free Python web service.

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn --chdir CAREERWAVEE/CW/api --workers 1 --threads 4 --bind 0.0.0.0:$PORT app:app`
- Render will provide `$PORT`

### Secrets

Set secret environment variables in Render’s dashboard rather than committing them in the repository.

Optional AI provider secret (required for live Groq features):
- `GROQ_API_KEY`

## Important notes

- Do not commit `.env` or any secret values.
- Use `.env.example` as a template for local environment variables.
- The app is designed to read environment variables from `.env` and parent directories.

## API endpoints

The Flask backend exposes several useful API endpoints from `CW.api.app`.

### Example endpoints

- `POST /recommend/profile`
- `POST /resume/enhance`
- `POST /recommend/dynamic`
- `POST /counselor/ask`
- `GET /career/insights/<career_name>`
- `GET /api/career-mindmap-image?career=<career_name>`

### Sample request

```bash
curl -X POST http://localhost:5050/recommend/profile \
  -H "Content-Type: application/json" \
  -d '{
    "marks10": "85",
    "marks12": "90",
    "skills": "programming, math, communication",
    "interests": "technology, data, education",
    "achievements": "science fair winner"
  }'
```

### Sample `resume/enhance`

```bash
curl -X POST http://localhost:5050/resume/enhance \
  -H "Content-Type: application/json" \
  -d '{
    "section": "objective",
    "content": "I want to become a software developer.",
    "career": "Software Engineer"
  }'
```

## Useful commands

- `git status` - check repo status
- `git add .` - stage changes
- `git commit -m "Add README and deployment config"`
- `git push origin main` - push to GitHub

## License

This repository does not include a license file. Add one if you want to share or open source the project.

## Production readiness

See [the audit and completion plan](docs/PRODUCTION_READINESS.md). A fresh clone starts in limited mode until validated ML models and datasets are supplied. Password recovery is disabled pending secure email delivery. /healthz reports process liveness and current model/data availability.
