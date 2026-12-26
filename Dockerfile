FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RADAR_BIND=0.0.0.0
WORKDIR /app
RUN mkdir data && chown 10001:10001 data
COPY radar/ radar/
USER 10001:10001
VOLUME ["/app/data"]
EXPOSE 8787
HEALTHCHECK --start-period=8s --interval=15s --timeout=5s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/readyz', timeout=4).read()"]
CMD ["python","-m","radar"]
