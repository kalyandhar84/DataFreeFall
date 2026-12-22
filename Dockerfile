FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml LICENSE README.md datafreefall.py industrial.py intelligence.py freshness.py sourceconfig.py ./
RUN pip install --no-cache-dir .
USER 10001
EXPOSE 8000
CMD ["uvicorn", "datafreefall:app", "--host", "0.0.0.0"]
