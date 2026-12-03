# Standard library only, so no pip step.
FROM python:3.12-slim
WORKDIR /srv
COPY node.py .
ENTRYPOINT ["python", "-u", "node.py"]
