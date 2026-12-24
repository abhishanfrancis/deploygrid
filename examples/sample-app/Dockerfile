FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc AS base
WORKDIR /service
RUN apk upgrade --no-cache
FROM base AS dependencies
COPY examples/sample-app/requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: --target /packages -r requirements.txt

FROM base
COPY --from=dependencies /packages /packages
ENV PYTHONPATH=/packages PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY examples/sample-app/main.py .
ARG REVISION=unversioned
ENV DEPLOYGRID_SHA=$REVISION
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
