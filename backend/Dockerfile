# API only. Inside this container there is no Docker, so the Repair tab reports "not_run".
# For test execution, run the backend on your own machine as the README describes.
FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --create-home repomind && mkdir /srv/data && chown repomind /srv/data
USER repomind
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
