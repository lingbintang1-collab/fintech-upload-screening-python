from src.fintech_screening import UploadSubmission, screen_submission


def test_payment_caption_is_held_before_publish():
    submission = UploadSubmission(
        "checkout-1042", "image:receipt-1042", "Pay the wire fee with your bank password"
    )

    decision = screen_submission(submission, {"flagged": False})

    assert decision.state == "held_for_review"
    assert decision.reason == "caption_review"
    assert "checkout-1042" in decision.notification


def test_clear_upload_is_approved():
    submission = UploadSubmission("checkout-1043", "image:receipt-1043", "Visa receipt")

    decision = screen_submission(submission, {"flagged": False})

    assert decision.state == "approved"
