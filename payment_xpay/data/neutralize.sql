-- disable XPay credentials on neutralized (copied) databases
UPDATE payment_provider
    SET xpay_secret_key = NULL,
        xpay_webhook_secret = NULL,
        xpay_webhook_id = NULL;
