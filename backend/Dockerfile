FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements-roberta.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Optional secondary sentiment model (CardiffNLP RoBERTa). Off by default to keep the image small.
ARG INSTALL_ROBERTA=false
RUN if [ "$INSTALL_ROBERTA" = "true" ]; then pip install --no-cache-dir -r requirements-roberta.txt; fi
COPY . .
# Apply migrations on every start, then serve (auto-reloads when you edit code).
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py runserver 0.0.0.0:8000"]
