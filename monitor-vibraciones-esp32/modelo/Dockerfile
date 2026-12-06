# Nodos virtuales para ver el tablero sin hardware
FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "numpy>=1.26" "paho-mqtt>=2.0"
COPY vibraciones ./vibraciones
COPY nodo_virtual.py modelo.json ./
CMD ["python", "-u", "nodo_virtual.py"]
