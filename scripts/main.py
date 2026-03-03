#I have my main.py that will orchestrate everything 
#So I have these two functions , just import the two steps that I have implemented so far and work with them 



# main.py

from data_generator import generate_logs, LOG_DIR
from upload_to_minio import upload_logs
from datetime import datetime
import json

def main(num_logs=5000):
    # Step 1: Generate logs
    logs = generate_logs(num_logs)
    filename = LOG_DIR / f"logs_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(filename, "w") as f:
        json.dump(logs, f, indent=2)
    
    print(f"Generated {len(logs)} logs at {filename}")

    # Step 2: Upload logs to MinIO
    upload_logs()


if __name__ == "__main__":
    main()