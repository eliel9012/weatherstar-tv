FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg mesa-va-drivers python3 python3-pil tzdata ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY . /app
# menos arenas do malloc = menos RAM com varias threads
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=2
CMD ["python3", "/app/tv.py"]
