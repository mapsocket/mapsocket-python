"""Receive MapSocket webhooks with FastAPI.

pip install mapsocket fastapi uvicorn
MAPSOCKET_WEBHOOK_SECRET=... uvicorn examples.webhook_fastapi:app
"""

import os
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request, Response

from mapsocket import EventType, WebhookVerificationError, verify_webhook

app = FastAPI()
WEBHOOK_SECRET = os.environ["MAPSOCKET_WEBHOOK_SECRET"]


@app.post("/webhooks/mapsocket", status_code=204)
async def mapsocket_webhook(
    request: Request,
    mapsocket_signature: Optional[str] = Header(default=None),
) -> Response:
    raw = await request.body()  # the raw bytes, before any JSON parsing
    try:
        event = verify_webhook(raw, mapsocket_signature, WEBHOOK_SECRET)
    except WebhookVerificationError as err:
        raise HTTPException(status_code=400, detail=err.message) from err

    if event["type"] == EventType.ARRIVED_AT_TRIP_DESTINATION:
        print("trip arrived:", (event["event"].get("trip") or {}).get("externalId"))
    return Response(status_code=204)
