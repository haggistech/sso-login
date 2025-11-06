FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY sso_login.py .

# Create directory for AWS credentials
RUN mkdir -p /root/.aws

# Make script executable
RUN chmod +x sso_login.py

# Set entrypoint
ENTRYPOINT ["python", "sso_login.py"]

# Default command (can be overridden)
CMD ["--help"]
