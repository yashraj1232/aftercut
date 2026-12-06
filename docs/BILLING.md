# Billing boundary

Real payments are deliberately disabled in server code. Checkout and webhook routes return HTTP 403. There is no environment switch to turn on charging. No payment credentials are requested or collected.

Prepared: configurable free/Creator/Pro plan records, user subscription status and expiry, monthly allowances, payment-event and credit-purchase tables, proposed pricing UI, and a provider registry for Razorpay, Cashfree, UPI and PayPal. UPI will use an eligible payment provider rather than an unverified standalone callback. Owner access bypasses credit caps and subscription requirements.

Not implemented: gateway SDK/API adapters, signed-webhook validation, checkout orders, refunds, real upgrade/downgrade checkout, purchase fulfillment, paid plan feature enforcement or billing reconciliation. These are future work, not functioning payment integrations. The free beta preserves the existing clipping/export features for all users.

Future adapter contract: create checkout using a server-selected plan and amount; persist an internal order; verify provider signature over raw webhook bytes; deduplicate on provider/event ID; verify amount/currency/order/account; atomically record payment and grant entitlement once; handle out-of-order/replayed events and expiry. Never trust browser payment-success claims. Add provider sandbox tests before merchant verification and separate explicit activation approval. Check provider eligibility and account requirements with the owner before signup; do not create or activate accounts automatically.
