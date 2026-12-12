# Python SDK

The maintained installation, authentication, examples and recovery guide is at
[Python SDK](https://readlint.com/docs/python).

The on-site guides are the source of user instructions. This repository keeps
implementation and [development/release notes](development.md).


## Read agent permissions

```python
with Readlint() as client:
    policy = client.get_agent_permissions()
```

The response has `agents_can_start_trials`, `agents_can_confirm_paid_orders`
and `agents_can_cancel_plans` booleans. Reads may be retried. Only the owner
can change policy at https://readlint.com/app/settings#agent-permissions.
Keys can read billing, request quotes, cancel plans and get Stripe links when billing is available.
Only a human starts a trial, from the plan link a quote returns. Key paid orders and
starting a plan now with a key are still being prepared.
Ordinary checks continue to use credits and incur usage charges under the
account's plan. MCP remains limited to evaluations.

## Billing

Plans: `starter` (USD 5 a month, includes USD 5 of credits) and `pro` (USD 20 a
month, includes USD 25 of credits). Extra usage costs USD 0.12 per million input
tokens on both. Billing status lists `plans`, `trial_days`, `reminder_days`,
`trial_credits_cents` and `usage_rate_cents_per_million`. A quote without a plan, including from
clients before 0.9.0, is for `starter`; plan choice and start-now need 0.9.0.

Without a saved card, a quote fails with `save_card_first` and an `action_url`
such as `https://readlint.com/app/billing/plan?plan=pro`. Give that link to a
human: on that page they choose the plan, start the 7-day free trial (with USD 1
of credits) or skip it, and save a card. Agents cannot start trials. Saving the
card with the trial also orders the chosen plan from the trial's end date: status
shows `plan`, `current_order_id`, `first_charge_at` and
`first_charge_total_cents`, and nothing is charged before that date. A reminder
comes 2 days before the first charge (`reminder_days`). Cancel before then and
nothing is charged; the trial keeps running until its end.

Checking an article with no plan, or after the trial credit is used, fails with
`evaluation_credit_exhausted`. Its message says what to do and its `action_url`
is the plan page for an account that never had a plan, or Billing
(`https://readlint.com/app/billing`) once the credit is used. Give the link to
a human. Clients 0.9.1 and later show both unchanged.

When status has `can_start_now: true`, starting now ends the trial and charges
the first fee today. It needs explicit payment confirmation (`paid_order_confirmed=True`)
and the owner's "Agents can confirm paid orders" setting; do it only when the
user asks to start the paid plan now. Like key orders, it returns
`agent_orders_unavailable` while key paid orders are gated. Without a
running trial and scheduled order it fails with `nothing_to_start`.

`get_billing_status()`, `create_billing_quote(plan="starter")` (or `"pro"`) and
`create_billing_portal()` return typed dictionaries.
`start_paid_plan_now(order_id, paid_order_confirmed=True, idempotency_key=...)` starts the status's
`current_order_id` now. `confirm_billing_order(quote_id, terms_version=...,
paid_order_confirmed=True, idempotency_key=..., start_now=False)` requires explicit consent.
Consumers must pass `start_now=True`: the paid plan starts as described in the quote, and withdrawal charges follow the quote disclosure and accepted Terms. The quote's `start_now_required`
says when it is needed; status `business` is true for business accounts, which
do not need it. Without it, a consumer order fails with `start_now_required`.
`cancel_billing_plan(idempotency_key=...)` freezes the original target.
All mutation keys are caller-supplied UUIDs, with no automatic retries.
Read status after uncertainty and reuse the same input to recover.

Quote/order/cancel/start-now responses export `BillingQuote`, `BillingOrder`,
`BillingCancellation`, `BillingStartedNow`, `PlanView`, `BillingStatus` and `BillingPortal` types. Accepted outcome
and current payment/access state are separate. A declined/authentication invoice
has a private action link; use it for the human payment step, then read status.
Key orders remain gated pending contract-email and legal verification.
`ReadlintError` preserves validated permission `action`, `settings_url` and
`retryable`, known Stripe, plan-page or Billing recovery `action_url`, and the API's
known credit messages. `as_dict()` includes them
when present. Other server text stays sanitized.

Consumer orders require an explicit start request. If an older client shows
`validation_error` for an order, read a fresh billing quote and its
`start_now_action`. Version 0.7.0 introduced this consent option; use 0.9.0 or later for plan choice
and the separate early-start operation. Review
`disclosure_text`, then explicitly use `--start-now`, `start_now=True` in Python,
or `startNow: true` in TypeScript. Billing in the web app is also available.
Never infer consent or automatically retry an order with a changed body.


## Access holds and recovery

New checks can fail with `contract_withdrawn` (403, withdrawal awaiting
resolution), `payment_required` (402, payment suspension), `evaluation_paused`
(503, service pause), or `usage_reconciliation_required` (503, a previous send
has no confirmed usage count). Retained reports remain readable with valid
authentication. Raw HTTP errors may have only a code, without an action URL. Released clients
through 0.9.2 translate these four codes to `api_error`, retaining the HTTP
status. Use Billing, saved reports and support to distinguish the cause; its
generic retry message does not authorize another purchase.

For payment suspension, open Billing and choose **Manage billing** to update
the card or finish authentication, then read status. If client billing status
returns `payment_action`, give its `action_url` to a person.
A saved card alone does not confirm payment. For withdrawal or an unresolved
usage hold, contact support. Wait for a service pause to lift. Do not create a
new key, duplicate evaluation or replacement paid order to clear these holds.
Keep the original submission key and body; bounded retries of 503 cannot fix
the cause. See [the full recovery guide](https://readlint.com/docs/limits).
