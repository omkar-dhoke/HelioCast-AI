# Use a lightweight Python base image
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /app

# CRITICAL: Install system-level dependencies for EasyOCR/OpenCV
# Without these, pdf2image and easyocr will crash complaining about missing libGL.so.1
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install them
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your application code (including your .joblib model)
COPY . .

# Create a non-root user (Hugging Face requires this for security)
RUN useradd -m -u 1000 user
USER user

# Hugging Face exposes port 7860 by default
ENV PORT=7860

# Command to run the app using Gunicorn
CMD gunicorn -b 0.0.0.0:7860 app:app
