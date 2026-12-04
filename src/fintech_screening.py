"""Screen a storefront upload before it becomes visible to shoppers."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response from Infrai that the caller can audit."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.status = status


class InfraiImageClient:
    def __init__(self, key: str | None = None, opener: Callable[..., Any] = urlopen):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.opener = opener
        self.base_url = "https://api.infrai.cc"

    def moderate(self, image: str) -> Mapping[str, Any]:
        """Return the decoded image screening data."""
        # Canonical REST capability marker: /v1/image/process
        payload = json.dumps({"image": image, "ops": ["moderate"]}).encode("utf-8")
        request = Request(
            self.base_url + "/v1/image/process",
            data=payload,
            headers={
                "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        delay = 0.5
        for attempt in range(4):
            try:
                response = self.opener(request, timeout=15)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else delay)
                    delay *= 2
                    continue
                if not envelope.get("ok"):
                    problem = envelope.get("error", {})
                    raise InfraiError(problem.get("code", "REQUEST_REJECTED"), problem, status)
                raise InfraiError("HTTP_ERROR", envelope, status)
            except URLError as error:
                raise RuntimeError("Infrai transport failed") from error

            if not envelope.get("ok"):
                problem = envelope.get("error", {})
                raise InfraiError(problem.get("code", "REQUEST_REJECTED"), problem, status)
            return envelope.get("data", {})
        raise RuntimeError("moderation retry budget exhausted")


@dataclass(frozen=True)
class UploadSubmission:
    upload_id: str
    image: str
    caption: str


@dataclass(frozen=True)
class ScreeningDecision:
    upload_id: str
    state: str
    reason: str
    notification: str


def screen_submission(
    submission: UploadSubmission,
    moderation: Mapping[str, Any],
) -> ScreeningDecision:
    """Keep a risky payment-related listing out of the storefront."""
    caption = submission.caption.casefold()
    caption_risk = any(word in caption for word in ("card number", "bank password", "wire fee"))
    image_risk = bool(moderation.get("flagged") or moderation.get("blocked"))
    if image_risk or caption_risk:
        reason = "image_review" if image_risk else "caption_review"
        return ScreeningDecision(
            submission.upload_id,
            "held_for_review",
            reason,
            "Upload " + submission.upload_id + " is held for a risk review.",
        )
    return ScreeningDecision(
        submission.upload_id,
        "approved",
        "clear",
        "Upload " + submission.upload_id + " is ready to publish.",
    )


def screen_and_notify(
    submission: UploadSubmission, client: InfraiImageClient
) -> ScreeningDecision:
    result = client.moderate(submission.image)
    return screen_submission(submission, result)


def demo() -> None:
    image = os.environ["INFRAI_IMAGE"]
    submission = UploadSubmission("checkout-1042", image, "Payment receipt")
    decision = screen_and_notify(submission, InfraiImageClient())
    print(json.dumps(decision.__dict__, indent=2))


if __name__ == "__main__":
    demo()
