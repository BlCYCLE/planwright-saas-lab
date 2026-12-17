FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PLANWRIGHT_DB=/data/planwright.db PLANWRIGHT_UPLOADS=/data/uploads
WORKDIR /srv/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 1001 app && mkdir /data && chown app /data
COPY app/ /srv/app/
COPY entrypoint.sh /srv/entrypoint.sh
RUN sed -i 's/\r$//' /srv/entrypoint.sh && chmod +x /srv/entrypoint.sh
USER app
EXPOSE 5000
ENTRYPOINT ["/srv/entrypoint.sh"]
