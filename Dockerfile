FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/data/models

WORKDIR /app

# Graphviz renders the concept map to an image on the server.
RUN apt-get update && apt-get install -y --no-install-recommends graphviz && rm -rf /var/lib/apt/lists/*

# Dependencies first, so code changes do not reinstall them.
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY app ./app
COPY ui ./ui
COPY scripts ./scripts

COPY .streamlit ./.streamlit

RUN useradd --create-home --uid 1000 tutor && mkdir -p /app/data && chown -R tutor:tutor /app
USER tutor

EXPOSE 8000 8501
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
