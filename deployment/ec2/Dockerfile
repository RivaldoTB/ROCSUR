FROM library/python@sha256:05a994d2344eb364cc186910f4fc8786a38215f39f00d0acc25bff33a08f4177
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home rocsur
COPY app.py db.py catalog_presentation.py branding.py merchandising.py customer_chat.py shopping_assistant.py cms.py mercado_pago.py schema.sql ./
COPY --chown=rocsur:rocsur data ./data
COPY --chown=rocsur:rocsur templates ./templates
COPY --chown=rocsur:rocsur static ./static
COPY --chown=rocsur:rocsur deployment ./deployment
USER rocsur
CMD ["python", "-m", "deployment.serve"]
