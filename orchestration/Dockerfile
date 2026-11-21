# Optional, local demo only. Airflow standalone is not production deployment.
FROM apache/airflow:3.1.0-python3.11
COPY --chown=airflow:root . /opt/cloudscale
RUN pip install --no-cache-dir "/opt/cloudscale[dbt]"
WORKDIR /opt/cloudscale
