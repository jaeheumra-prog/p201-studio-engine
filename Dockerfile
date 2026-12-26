FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -r requirements.lock && pip install --no-cache-dir --no-deps .
RUN useradd --create-home --uid 10001 studio && mkdir -p /data && chown studio:studio /data
USER studio
ENV P201_DATA_DIR=/data
EXPOSE 8201
VOLUME ["/data"]
CMD ["p201", "--host", "0.0.0.0", "--port", "8201", "--no-browser"]
