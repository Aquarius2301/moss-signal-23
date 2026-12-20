FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps kept minimal; requests/bs4/google-genai work with pure Python wheels.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run once and exit. Requires GEMINI_API_KEY (or API_KEY) for upload.
CMD ["python", "main.py"]
