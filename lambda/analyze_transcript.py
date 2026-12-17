import json
import time
import urllib.parse
from decimal import Decimal

import boto3

s3 = boto3.client("s3")
comprehend = boto3.client("comprehend")
table = boto3.resource("dynamodb").Table("callsense-calls")


def redact(text):
    """Replace every private item Comprehend finds with a tag like [CREDIT_DEBIT_NUMBER]."""
    found = comprehend.detect_pii_entities(Text=text, LanguageCode="en")["Entities"]
    types = set()
    # Work from the end of the text so earlier positions stay correct
    for item in sorted(found, key=lambda e: e["BeginOffset"], reverse=True):
        tag = f"[{item['Type']}]"
        text = text[: item["BeginOffset"]] + tag + text[item["EndOffset"]:]
        types.add(item["Type"])
    return text, sorted(types)


def lambda_handler(event, context):
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        # 1. Read the transcript that Transcribe wrote
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        text = json.loads(body)["results"]["transcripts"][0]["transcript"]

        # 2. Hide private data (everything Comprehend flags, whatever its confidence)
        clean_text, pii_types = redact(text)

        # 3. Find the mood of the call, using the clean text
        result = comprehend.detect_sentiment(Text=clean_text[:4500], LanguageCode="en")
        scores = result["SentimentScore"]

        # 4. Save a clean copy in the redacted/ folder
        call_id = key.split("/")[-1].replace(".json", "")
        clean_key = f"redacted/{call_id}.json"
        s3.put_object(
            Bucket=bucket,
            Key=clean_key,
            Body=json.dumps(
                {
                    "call_id": call_id,
                    "transcript": clean_text,
                    "pii_types_hidden": pii_types,
                }
            ),
            ContentType="application/json",
        )

        # 5. Save the result row (DynamoDB needs Decimal, not float)
        table.put_item(
            Item={
                "call_id": call_id,
                "created_at": int(time.time()),
                "sentiment": result["Sentiment"],
                "positive": Decimal(str(round(scores["Positive"], 4))),
                "negative": Decimal(str(round(scores["Negative"], 4))),
                "neutral": Decimal(str(round(scores["Neutral"], 4))),
                "mixed": Decimal(str(round(scores["Mixed"], 4))),
                "transcript_key": clean_key,
                "pii_types": pii_types,
            }
        )

        # 6. Delete the original only after everything above worked
        s3.delete_object(Bucket=bucket, Key=key)
        print(f"Redacted {len(pii_types)} type(s) of private data for {call_id}")

    return {"statusCode": 200}