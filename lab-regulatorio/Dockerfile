# Java 17 y Spark 4.1.1: lo mismo que AWS Glue 6.0.
FROM eclipse-temurin:17-jre AS java

FROM apache/airflow:slim-3.4.0-python3.12
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH="/opt/java/openjdk/bin:${PATH}"
RUN pip install --no-cache-dir \
      "apache-airflow==3.4.0" apache-airflow-providers-postgres pyarrow "pyspark==4.1.1" \
      --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt
