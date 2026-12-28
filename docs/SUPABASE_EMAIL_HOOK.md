# Supabase Send Email Hook for ALPHA AI 6.0

The HTTP receiver is implemented at both `POST /` and `POST /hooks/send-email`.
The current Supabase configuration shown for this project points to the service root,
so `POST /` is intentionally supported. Normal browser `GET /` requests still serve
the ALPHA AI interface.

## Required Railway variables

Configure these in the Railway service that runs `server.py`:

- `SEND_EMAIL_HOOK_SECRET`: paste the exact existing Standard Webhooks secret from
  Supabase Authentication > Hooks. Do not generate a different secret unless both
  Supabase and Railway are deliberately rotated together.
- `RESEND_API_KEY`: API key from the email delivery provider Resend.
- `ALPHA_EMAIL_FROM`: sender identity on a domain verified with Resend, for example
  `ALPHA AI <auth@your-verified-domain.example>`.

Never commit these values to GitHub or put them in frontend code.

## Supported email actions

- `signup`: Persian account confirmation email
- `recovery`: Persian password recovery email
- `invite`, `magiclink`, `email_change`, `reauthentication`: Persian transactional templates

The receiver verifies Standard Webhooks headers (`webhook-id`, `webhook-timestamp`,
`webhook-signature`) against the raw request body before sending. It rejects stale
timestamps, invalid signatures, unsupported action types, and oversized payloads.
The provider request has a short timeout to fit the Supabase Auth hook time budget.

## Supabase setting

Keep the existing HTTPS hook enabled and keep the existing secret unchanged. The
configured endpoint may remain the service root URL; the server routes POST requests
to `/` to the email hook while continuing to serve the web interface for GET requests.

## Deployment and verification

1. Merge this change only after CI passes.
2. Add the three Railway variables above and redeploy.
3. Confirm the sender domain and Resend API key are active.
4. Trigger a test signup using an address you control.
5. Check Railway logs and Resend delivery events. Do not log request bodies, tokens,
   email addresses, or signing secrets.
