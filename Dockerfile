FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --create-home --uid 10001 smartbuy \
    && mkdir /app/data \
    && chown smartbuy /app/data
COPY app ./app
USER smartbuy
EXPOSE 8000
CMD ["sh", "-c", "python -m app.database.seed && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
