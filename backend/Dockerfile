FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --system --no-create-home app
# The app user must own the files. Copied files keep the permissions they have on your
# computer, and some computers let only the owner read them.
COPY --chown=app . .
USER app

EXPOSE 8000
CMD ["sh", "start.sh"]
