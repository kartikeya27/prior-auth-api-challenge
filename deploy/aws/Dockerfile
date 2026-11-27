FROM prior-auth-api:local

USER root

RUN mkdir -p /etc/rds

COPY global-bundle.pem /etc/rds/global-bundle.pem

RUN chmod 0444 /etc/rds/global-bundle.pem

USER 10001:10001
