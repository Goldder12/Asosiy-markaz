FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

WORKDIR /app
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/prod.txt

COPY . .
RUN useradd --create-home --uid 10001 app && mkdir -p logs tmp && chown -R app:app /app
USER app

EXPOSE 8000
# collectstatic ishga tushishda (SECRET_KEY va boshqa sirlar muhitdan keladi, imijga kirmaydi)
CMD ["sh", "docker/entrypoint.sh"]
