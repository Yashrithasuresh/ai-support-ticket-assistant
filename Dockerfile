FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8501
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home desk
COPY --chown=desk:desk . .
RUN mkdir -p data && chown desk:desk data
USER desk
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8501')+'/_stcore/health')"
CMD ["sh", "-c", "alembic upgrade head && streamlit run app.py --server.address 0.0.0.0 --server.port ${PORT:-8501}"]
