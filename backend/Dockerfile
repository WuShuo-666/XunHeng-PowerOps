FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN ulimit -n 1024 && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY artifacts/ /app/artifacts/
RUN groupadd --system power && useradd --system --gid power power && mkdir -p /app/var/attachments /app/backend/staticfiles && chown -R power:power /app/var /app/backend/staticfiles
USER power
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn power_config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 90 --access-logfile -"]
