FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Downloads the Chromium binary plus every system library it needs (fonts,
# codecs, etc.) - required for the real obilet.com scraper (Playwright).
RUN playwright install --with-deps chromium

COPY . .
RUN mkdir -p /app/data

ENV DATABASE_URL=sqlite:////app/data/quake_fare_relief.db

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
