FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY requirements-onnx.txt .
RUN pip install --no-cache-dir -r requirements-onnx.txt

# Install basic-pitch without TensorFlow. With ONNX Runtime present and
# TensorFlow absent, basic-pitch selects its bundled nmp.onnx model.
RUN pip install --no-cache-dir basic-pitch==0.4.0 --no-deps

COPY . .

RUN mkdir -p temp

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
