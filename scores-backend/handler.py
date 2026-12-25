"""The shared Top 10 for Trash Panda Heist.

Runs on Lambda behind a public Function URL, and stores scores in one DynamoDB table.
The only things kept about a player are 3 letters, their total haul, the night they reached and the date.

The game runs on the player's own device, so nothing here can fully prove a score is real.
These checks stop the easy ways of faking one and keep a spammer from running up a bill.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

import boto3
from botocore.exceptions import ClientError

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
SECRET = os.environ["RUN_SECRET"].encode()
ALLOWED_ORIGINS = set(os.environ["ALLOWED_ORIGINS"].split(","))

# The public site can only post to the real list, and a test copy on localhost only to the test list.
LISTS = {"/scores": "score", "/scores/test": "score#test"}

TOP = 10                    # how many the list shows
KEEP = 100                  # how many scores each list holds; anything lower gets deleted
MAX_POSTS_PER_HOUR = 30     # per visitor
MAX_PER_NIGHT = 800         # more than every snack in the biggest warehouse
MIN_NIGHT_SECONDS = 8       # nobody can get in and out faster than this
MAX_RUN_SECONDS = 3 * 3600  # a start ticket stops working after this
MAX_BODY_BYTES = 1024

INITIALS = re.compile(r"^[A-Z]{3}$")
NOT_ALLOWED = {
    "ASS", "CUM", "COC", "COK", "DIC", "DIK", "FAG", "FCK", "FKU", "FUC", "FUK", "FUQ", "GAY",
    "HOE", "JEW", "KKK", "KYS", "NAZ", "NGR", "NIG", "PIS", "RAP", "RPE", "SEX", "SHT", "SLT",
    "TIT", "VAG", "WTF",
}


def reply(status, body, cache="no-store"):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": cache},
        "body": json.dumps(body),
    }


def sign(text):
    return hmac.new(SECRET, text.encode(), hashlib.sha256).hexdigest()[:32]


def new_ticket():
    """Handed out when a game starts, so a score has to come from a game that really ran that long."""
    stamp = f"{int(time.time())}.{secrets.token_hex(8)}"
    return f"{stamp}.{sign(stamp)}"


def read_ticket(ticket):
    """Returns (seconds since the game started, the ticket's id), or None if it's not one of ours."""
    if not isinstance(ticket, str) or len(ticket) > 100 or ticket.count(".") != 2:
        return None
    stamp, sig = ticket.rsplit(".", 1)
    if not hmac.compare_digest(sig, sign(stamp)):
        return None
    started, ticket_id = stamp.split(".")
    age = int(time.time()) - int(started)
    if age < 0 or age > MAX_RUN_SECONDS:
        return None
    return age, ticket_id


def use_ticket(ticket_id):
    """A ticket buys one score. Returns False if it was already spent."""
    try:
        TABLE.put_item(
            Item={"pk": f"used#{ticket_id}", "sk": "x", "expires": int(time.time()) + MAX_RUN_SECONDS + 3600},
            ConditionExpression="attribute_not_exists(pk)",
        )
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def too_many_posts(source_ip):
    """Counts posts per visitor. The address is scrambled, changes every hour and deletes itself."""
    hour = int(time.time() // 3600)
    key = "rate#" + sign(f"{source_ip}|{hour}")
    result = TABLE.update_item(
        Key={"pk": key, "sk": "n"},
        UpdateExpression="ADD #c :one SET #e = :e",
        ExpressionAttributeNames={"#c": "count", "#e": "expires"},
        ExpressionAttributeValues={":one": 1, ":e": int(time.time()) + 7200},
        ReturnValues="UPDATED_NEW",
    )
    return result["Attributes"]["count"] > MAX_POSTS_PER_HOUR


def highest(pk, limit):
    return TABLE.query(
        KeyConditionExpression="pk = :p",
        ExpressionAttributeValues={":p": pk},
        ScanIndexForward=False,
        Limit=limit,
    )["Items"]


def public_row(item):
    return {
        "initials": item["initials"],
        "score": int(item["score"]),
        "night": int(item["night"]),
        "day": item["day"],
    }


def top_list(pk):
    return [public_row(i) for i in highest(pk, TOP)]


def trim(pk):
    """Keeps the table small no matter how many games get played."""
    for item in highest(pk, KEEP + 25)[KEEP:]:
        TABLE.delete_item(Key={"pk": pk, "sk": item["sk"]})


def whole_number(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def post_score(event, pk):
    headers = event.get("headers") or {}
    origin = headers.get("origin")
    if origin not in ALLOWED_ORIGINS or origin.startswith("http://localhost") != (pk == "score#test"):
        return reply(403, {"error": "wrong_site"})
    source_ip = event["requestContext"]["http"].get("sourceIp", "unknown")
    if too_many_posts(source_ip):
        return reply(429, {"error": "slow_down"})

    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8", "replace")
    if len(raw) > MAX_BODY_BYTES:
        return reply(400, {"error": "bad_request"})
    try:
        data = json.loads(raw)
    except ValueError:
        return reply(400, {"error": "bad_request"})
    if not isinstance(data, dict):
        return reply(400, {"error": "bad_request"})

    initials = data.get("initials")
    score, night = data.get("score"), data.get("night")
    if not isinstance(initials, str) or not INITIALS.match(initials) or initials in NOT_ALLOWED:
        return reply(422, {"error": "bad_initials"})
    # Reaching night 5 means four nights were won, and only won nights score.
    if not whole_number(night, 2, 999) or not whole_number(score, 1, (night - 1) * MAX_PER_NIGHT):
        return reply(400, {"error": "bad_request"})

    ticket = read_ticket(data.get("ticket"))
    if not ticket:
        return reply(422, {"error": "not_believable"})
    age, ticket_id = ticket
    if age < (night - 1) * MIN_NIGHT_SECONDS:
        return reply(422, {"error": "not_believable"})
    if not use_ticket(ticket_id):
        return reply(422, {"error": "not_believable"})

    # The score goes first in the sort key, padded, so the table keeps itself in score order.
    sort_key = f"{score:06d}#{int(time.time())}#{ticket_id}"
    TABLE.put_item(Item={
        "pk": pk,
        "sk": sort_key,
        "initials": initials,
        "score": score,
        "night": night,
        "day": time.strftime("%Y-%m-%d", time.gmtime()),
    })
    trim(pk)
    best = highest(pk, TOP)
    place = next((n + 1 for n, item in enumerate(best) if item["sk"] == sort_key), None)
    return reply(200, {"place": place, "scores": [public_row(i) for i in best]})


def lambda_handler(event, context):
    http = event["requestContext"]["http"]
    method, path = http["method"], http["path"].rstrip("/")
    try:
        if method == "GET" and path in LISTS:
            return reply(200, {"scores": top_list(LISTS[path])}, cache="max-age=5")
        if method == "POST" and path in LISTS:
            return post_score(event, LISTS[path])
        if (method, path) == ("GET", "/start"):
            return reply(200, {"ticket": new_ticket()})
        return reply(404, {"error": "not_found"})
    except ClientError as e:
        # Only the error code gets logged, never what a visitor sent.
        print("dynamodb error:", e.response["Error"]["Code"])
        return reply(503, {"error": "busy"})
