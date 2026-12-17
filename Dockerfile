# Command Injection Lab — intentionally vulnerable training app.
# Debian slim gives us a real `ping` and a normal shell, so the classic
# injection payloads (;  |  $()  `...`  ${IFS}  etc.) behave as students expect.
FROM python:3.12-slim

# iputils-ping provides the `ping` binary the app shells out to.
RUN apt-get update \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code, templates, static assets, and the flag files.
COPY . .

EXPOSE 5000

# Run the vulnerable app. (Flask dev server is fine for a local lab.)
CMD ["python", "app.py"]
