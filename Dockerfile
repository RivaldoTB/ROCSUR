FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080 MYSQL_TLS=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 rocsur
COPY app.py db.py catalog_presentation.py branding.py merchandising.py customer_chat.py shopping_assistant.py cms.py mercado_pago.py schema.sql ./
COPY --chown=rocsur:rocsur data ./data
COPY --chown=rocsur:rocsur templates ./templates
COPY --chown=rocsur:rocsur static ./static
COPY --chown=rocsur:rocsur deployment ./deployment
USER rocsur
EXPOSE 8080
CMD ["python", "-m", "deployment.serve"]
