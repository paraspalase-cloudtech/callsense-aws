import re
import time
import urllib.parse

import boto3

transcribe = boto3.client("transcribe")

# Replace with your own output bucket name when you deploy
OUTPUT_BUCKET = "YOUR-OUTPUT-BUCKET"


def lambda_handler(event, context):
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        name_part, extension = key.rsplit(".", 1)
        safe_name = re.sub(r"[^0-9a-zA-Z._-]", "-", name_part)
        job_name = f"{safe_name}-{int(time.time())}"

        transcribe.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": f"s3://{bucket}/{key}"},
            MediaFormat=extension.lower(),
            LanguageCode="en-IN",
            OutputBucketName=OUTPUT_BUCKET,
            OutputKey=f"transcripts/{job_name}.json",
            Settings={"ShowSpeakerLabels": True, "MaxSpeakerLabels": 2},
        )
        print(f"Started job {job_name}")

    return {"statusCode": 200}