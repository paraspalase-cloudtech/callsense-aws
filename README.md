# CallSense

AI-powered contact center analytics on AWS. CallSense turns a customer support call recording into a transcript, hides private details, scores the mood of the call, and shows the results on a dashboard. It is fully serverless and runs in the Mumbai region (ap-south-1).

![CallSense dashboard](docs/dashboard.png)

▶ [Watch the 2-minute demo video](docs/callsense-demo.mp4) (narrated with an AI-generated voice)



https://github.com/user-attachments/assets/07b1f1ca-408c-4830-8fdd-623b9791c7d7



## How it works

```mermaid
flowchart LR
    A["Call recording<br/>(MP3 / WAV / M4A)"] --> B[("S3 input bucket")]
    B -->|"new file event"| C["Lambda:<br/>start-transcribe"]
    C --> D["Amazon Transcribe<br/>speech to text"]
    D --> E[("S3 output bucket<br/>transcripts/")]
    E -->|"new file event"| F["Lambda:<br/>analyze-transcript"]
    F --> G["Amazon Comprehend<br/>find private data + mood"]
    F --> H[("S3 output bucket<br/>redacted/")]
    F --> I[("DynamoDB<br/>one row per call")]
    I --> J["Lambda:<br/>dashboard"]
    J --> K["Dashboard web page"]
```

1. A recording uploaded to the input bucket starts a Lambda function.
2. The function starts an Amazon Transcribe job, with speaker labels for agent and customer.
3. Transcribe writes the transcript to the output bucket, which starts a second Lambda function.
4. That function asks Amazon Comprehend to find private data (names, phone numbers, card numbers) and replaces each item with a tag like `[CREDIT_DEBIT_NUMBER]`.
5. It saves the clean transcript in `redacted/`, records the mood in DynamoDB, and deletes the original transcript only after everything else succeeded.
6. A third Lambda function reads DynamoDB and serves the dashboard page.

## Features

- Automatic speech-to-text with speaker labels
- Privacy first: private data is hidden before anything is stored
- Mood detection (positive, negative, neutral, mixed) with scores
- Dashboard with call totals, mood breakdown and the kinds of data hidden
- Least-privilege IAM permissions for each function
- Pay-per-use services only, with an AWS Budgets alert

## AWS services used

Amazon S3, AWS Lambda, Amazon Transcribe, Amazon Comprehend, Amazon DynamoDB, AWS IAM, Amazon CloudWatch, AWS Budgets

## Results from testing

I tested the pipeline with a fake two-person support call about a late delivery. All names and numbers are made up.

- The phone number and card number were found and hidden. Most spoken names were hidden too.
- The call scored mostly neutral overall, even though the customer starts frustrated.

## Known limits

- **One name was missed.** When a customer said their own name while introducing themselves, Comprehend did not flag it. Automatic detection is not perfect.
- **Transcribe dropped some digits** from numbers spoken quickly, so the stored numbers were shorter than the real ones.
- **Whole-call mood hides frustration.** Polite lines from the agent and a friendly goodbye pull the score toward neutral. A better design would score only the customer's lines, or each sentence, and flag any strongly negative part.
- **No AI summary yet.** The Amazon Bedrock summary step is designed, but my account returned "Operation not allowed" from Bedrock, so it is not part of this version.
- **No live phone calls.** This version uses recorded calls. Connecting Amazon Connect for live calls is a next step.
- Tested with one fake English call only.

## Next steps

- Score the mood of customer lines only
- Add the Bedrock call summary
- Connect Amazon Connect for live calls
- Add login and multi-tenant isolation
- Support Hindi and Marathi calls

## Repository

```
lambda/
  lambda_function.py      starts the Transcribe job
  analyze_transcript.py   hides private data and scores the mood
  dashboard.py            builds the dashboard page
docs/
  dashboard.png           dashboard screenshot
```

## Cost and safety

All services are pay-per-use. The dashboard link was public only while recording the demo and has been removed. No real customer data was used, and no keys or passwords are stored in this repository.

Built by Paras Palase.
