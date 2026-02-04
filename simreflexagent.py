import boto3 
import psycopg2
from datetime import datetime
from better_profanity import profanity 
from transformers import pipeline
import json

profanity.load_censor_words()
toxicity_model = pipeline(
    "text-classification",
    model="unitary/toxic-bert"
)
sentiment_model = pipeline(
    "sentiment-analysis"
)
bedrock_runtime = boto3.client(
    "bedrock-runtime",
    region_name="ap-south-1"
)
MODEL_ID = "meta.llama3-8b-instruct-v1:0"
def keyword_check(comment):
    contains_bad=profanity.contains_profanity(comment)
    if contains_bad:
        return "unsafe","Profaunty detected"
    return "safe","No profanity"
def nlp_classifier_check(comment):
    result = toxicity_model(comment)
    label = result[0]["label"]
    score = result[0]["score"]
    if label.lower() in ["toxic", "threat", "insult"] and score > 0.5:
        return "unsafe", f"Toxicity detected: {label}"
    sentiment_result = sentiment_model(comment)
    sentiment_label = sentiment_result[0]["label"]
    sentiment_score = sentiment_result[0]["score"]
    if sentiment_label.upper() == "NEGATIVE" and sentiment_score > 0.85:
        return "unsafe", "Negative sentiment detected"
    return "safe", "Comment is safe"
def bedrock_semantic_check(comment):

    prompt = f"""
You are a strict content moderator.

Classify the comment as SAFE or UNSAFE.

Rules:
- UNSAFE if toxic, hateful, abusive, threatening, sexual, or harmful
- SAFE if polite, neutral, or normal
- Reply ONLY one word: SAFE or UNSAFE

Comment:
{comment}
"""

    request_body = {
        "prompt": prompt,
        "max_gen_len": 50,
        "temperature": 0.0,
        "top_p": 0.9
    }

    try:
        response = bedrock_runtime.invoke_model(
            modelId=MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(request_body)
        )

        raw_output = response["body"].read().decode("utf-8")

        parsed = json.loads(raw_output)
        model_reply = parsed["generation"].strip().upper()

        print("Bedrock RAW:", model_reply)  # Debug if needed

        if "UNSAFE" in model_reply:
            return "unsafe", "Bedrock semantic unsafe"

        return "safe", "Bedrock semantic safe"

    except Exception as e:
        print("Bedrock ERROR:", str(e))
        return "safe", "Bedrock failed"


def agent_dec(comment):
    keywrd_status,keywrd_reason=keyword_check(comment)
    if keywrd_status=="unsafe":
        return "BLOCKED",keywrd_reason
    nlp_status,nlp_reason=nlp_classifier_check(comment)
    if nlp_status=="unsafe":
        return "BLOCKED",nlp_reason
    semantic_status,semantic_reason=bedrock_semantic_check(comment)
    if semantic_status=="unsafe":
        return "BLOCKED",semantic_reason
    return "ALLOWED","Comment is safe"
def store_comment(comment,decision,reason):
    try:
        conn=psycopg2.connect(
            host="localhost",
            database="comment_db",
            user="postgres",
            password="admin1234"
        )
        cursor=conn.cursor()
        create_tbl="""
        CREATE TABLE IF NOT EXISTS comment_table(
            id SERIAL PRIMARY KEY,
            comment_text TEXT,
            status VARCHAR(10),
            reason TEXT,
            created_at TIMESTAMP
        );
        """
        cursor.execute(create_tbl)
        conn.commit()
        insert_q="""
        INSERT INTO comment_table(
        comment_text,status,reason,created_at)VALUES(%s,%s,%s,%s)"""
        cursor.execute(
            insert_q,
            (comment,decision,reason,datetime.now())
        )
        conn.commit()
        conn.close()
    except Exception as e:
            print("DB ERROR:",str(e))
def main():
    while True:
        comment=input("Enter the comment i will check uu(type exit to get out off)")
        if comment.lower()=="exit":
            print("Im out byee Tata")
            break
        if comment.strip()=="":
            print("Write something i need to judge you")
            continue
        decision,reason=agent_dec(comment)
        if decision=="ALLOWED":
            print("U got it",comment)
        else:
            print("We block u get out",reason)
        store_comment(comment,decision,reason)
if __name__=="__main__":
    main()

    
