"""Receive MapSocket webhooks with Flask.

pip install mapsocket flask
MAPSOCKET_WEBHOOK_SECRET=... flask --app examples/webhook_flask.py run
"""

import os

from flask import Flask, abort, request

from mapsocket import EventType, WebhookVerificationError, verify_webhook

app = Flask(__name__)
WEBHOOK_SECRET = os.environ["MAPSOCKET_WEBHOOK_SECRET"]


@app.post("/webhooks/mapsocket")
def mapsocket_webhook():
    try:
        event = verify_webhook(
            request.get_data(),  # the raw bytes, not request.json
            request.headers.get("mapsocket-signature"),
            WEBHOOK_SECRET,
        )
    except WebhookVerificationError as err:
        abort(400, err.message)

    if event["type"] == EventType.ENTERED_GEOFENCE:
        geofence = event["event"].get("geofence") or {}
        print(f"{event['event']['userId']} entered {geofence.get('tag')}/{geofence.get('externalId')}")
    return "", 204
