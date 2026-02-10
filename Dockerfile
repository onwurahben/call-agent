# Base Python image
FROM python:3.11-slim

# Set workdir
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot code
COPY . .

# Expose the port your webhook will listen on
EXPOSE 8000

# Command to run your FastAPI/Vapi webhook
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
