FROM python:3.13-alpine
RUN apk add --no-cache tzdata
WORKDIR /app
COPY relay.py service.py ./
CMD ["python", "-Bu", "/app/service.py"]
