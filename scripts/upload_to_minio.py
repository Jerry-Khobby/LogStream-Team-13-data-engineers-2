# upload_to_minio.py

import os
import time
from pathlib import Path
from minio import Minio
from minio.error import S3Error
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")
MINIO_BUCKET = os.getenv("MINIO_BUCKET")
MINIO_SECURE = os.getenv("MINIO_SECURE", "False").lower() == "true"

# Initialize MinIO client
client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=MINIO_SECURE,
)

def wait_for_minio(retries=10, delay=5):
    """Wait for MinIO service to be ready before uploading."""
    for i in range(retries):
        try:
            if client.bucket_exists(MINIO_BUCKET):
                print(f"MinIO bucket '{MINIO_BUCKET}' exists, ready to upload.")
                return
            else:
                # Create the bucket if it does not exist
                client.make_bucket(MINIO_BUCKET)
                print(f"Created bucket '{MINIO_BUCKET}'.")
                return
        except S3Error:
            print(f"MinIO not ready yet, retrying in {delay} seconds...")
            time.sleep(delay)
    raise RuntimeError("MinIO not available after retries")

def upload_logs():
    logs_dir = Path("logs")

    if not logs_dir.exists():
        print("Logs directory not found.")
        return

    wait_for_minio()

    for file_path in logs_dir.glob("*.json"):
        object_name = file_path.name

        try:
            client.fput_object(
                bucket_name=MINIO_BUCKET,
                object_name=object_name,
                file_path=str(file_path),
            )
            print(f"Uploaded {object_name} to MinIO bucket '{MINIO_BUCKET}'")
        except S3Error as e:
            print(f"Error uploading {object_name}: {e}")

if __name__ == "__main__":
    upload_logs()