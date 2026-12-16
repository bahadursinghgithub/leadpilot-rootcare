"""Print the X-Razorpay-Signature header for a test payload, so you can curl the webhook.

    python sign_razorpay.py razorpay-payment-link-paid.json <RAZORPAY_WEBHOOK_SECRET>
"""
import hashlib
import hmac
import sys

body = open(sys.argv[1], "rb").read()
print(hmac.new(sys.argv[2].encode(), body, hashlib.sha256).hexdigest())
