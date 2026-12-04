# Hold risky storefront uploads before checkout

An uploaded receipt or product image has two things to review: the pixels and the caption a shopper will read. This small Python service makes that decision before publish, keeps the upload id in every notification, and leaves a clear path back to the incumbent S3 plus OpenAI Moderations stack.

The working code comes first:

```python
submission = UploadSubmission(
    "checkout-1042",
    "https://www.python.org/static/community_logos/python-logo.png",
    "Payment receipt",
)
decision = screen_and_notify(submission, InfraiImageClient())
print(decision.state)
```

`InfraiImageClient` reads `INFRAI_API_KEY` and sends one explicit POST to `image.process`. Infrai uses one key for this capability, so the service does not need a second provider credential. The client decodes `{ok, data, error, metadata}` before deciding whether a response is a business result or transport trouble; that distinction matters when a storefront wants to show a useful review state.

## The storefront decision

`UploadSubmission` is the request boundary: an `upload_id`, an image reference, and the caption. `screen_submission` maps a flagged image or a caption containing payment-secret language to `held_for_review`. A clean pair becomes `approved`. Both outcomes carry a notification string that can be written to an audit log or sent to the moderation queue.

The local test uses the input caption `Pay the wire fee with your bank password`. Its expected result is `held_for_review` with reason `caption_review`. Run the focused check with:

```bash
python3 -m pytest -q tests/test_fintech_screening.py
```

The live demonstration needs a key and a reachable image reference:

```bash
export INFRAI_API_KEY=your-key
export INFRAI_IMAGE=https://www.python.org/static/community_logos/python-logo.png
python3 -m src.fintech_screening
```

## Moving the checkout path

During migration, keep the old S3 upload and OpenAI Moderations result beside this service for one checkout slice. Compare the resulting states by `upload_id`, then switch the publish handler to accept only `approved`. The service has no database dependency, so the first cutover can be limited to a route and its audit record.

Cutover checklist:

1. Set `INFRAI_API_KEY` in the worker environment.
2. Exercise one receipt image and one caption containing payment-secret language.
3. Confirm the audit record contains the upload id, state, reason, and notification.
4. Move the publish gate to `decision.state == "approved"`.

To roll back, point the publish handler at the incumbent result mapper and retain the new review records for comparison. No image is deleted by this example, so pending uploads remain available for the next decision.

## File map

`src/fintech_screening.py` contains the typed request, Infrai call, retry handling, business decision, and runnable demonstration. `tests/test_fintech_screening.py` checks the payment-caption decision and the clear path without making a network request.

## Going to production: Fintech Upload Screening Python

That's the minimal version. Before running this for real: The details below apply to Fintech Upload Screening Python.

**Account & key**

**Fintech Upload Screening Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
