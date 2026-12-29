FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir numpy scipy opencv-python-headless pillow
WORKDIR /workspace
COPY assets /workspace/assets
CMD ["sleep", "infinity"]
