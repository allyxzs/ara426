FROM python:3.12-slim
# HOST=0.0.0.0 vale só dentro do contêiner (necessário p/ o mapeamento de
# porta); quem limita o acesso no host é o docker-compose.yml (127.0.0.1).
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=4260 ARA426_DB=/data/pulse.db
WORKDIR /app
COPY src/server.py /app/server.py
COPY web /app/web
RUN mkdir -p /data && chown -R 10001:10001 /app /data
USER 10001:10001
EXPOSE 4260
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:4260/api/monitors', timeout=2)" || exit 1
CMD ["python", "server.py"]
