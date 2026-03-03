#I have my main.py that will orchestrate everything 
#So I have these two functions , just import the two steps that I have implemented so far and work with them 



# main.py

from data_generator import generate_logs, LOG_DIR
from upload_to_minio import upload_logs
from datetime import datetime
from data_analytics import (
    download_logs_from_minio,
    clean_and_validate,
    calculate_error_rate,
    most_common_errors,
    log_volume_trends,
)
from load import load_to_postgres,create_analytics_tables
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
    
    
    # Step 3: Download from MinIO
    df = download_logs_from_minio()
    
    # Step 4: Clean & Validate
    df_clean = clean_and_validate(df)
    
    
    load_to_postgres(df_clean)

    # Step 5: Create analytics tables
    create_analytics_tables()
    
    
    # Step 6: Analytics
    calculate_error_rate(df_clean)
    most_common_errors(df_clean)
    log_volume_trends(df_clean)
    
    



if __name__ == "__main__":
    main()