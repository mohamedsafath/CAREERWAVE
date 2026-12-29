# Email Provider Configuration & Production Activation Checklist

## 1. Supported Providers (`services/email_service.py`)
1. **`disabled` (Default):** `DisabledEmailProvider` fails closed; `/api/auth/forgot-password` and `/api/auth/reset-password` return HTTP `503`.
2. **`mock` (Automated Testing):** `MockEmailProvider` captures emails in memory with zero network calls.
3. **`smtp` (Production/Staging):** `SMTPEmailProvider` sends via `smtplib.SMTP` (STARTTLS on port 587) or `smtplib.SMTP_SSL` (port 465) with a 10-second timeout.

## 2. Zero-Cost Email Delivery Options for Future Deployment
Free-tier SMTP relays compatible with `SMTPEmailProvider` (no paid subscription required for low-volume student recovery):
- **Brevo (formerly Sendinblue) Free Tier:** Standard SMTP relay (`smtp-relay.brevo.com:587`), up to 300 emails/day free.
- **Resend / Mailtrap / Gmail App Password (dev only):** Standard SMTP credentials.
*Note: Actual provider account creation, DNS/SPF/DKIM domain verification, and live email delivery testing have NOT been performed yet.*

## 3. Production Activation Checklist
- [ ] Configure a verified sender domain (SPF, DKIM, DMARC) with your chosen SMTP provider.
- [ ] Set `CAREERWAVE_PUBLIC_BASE_URL=https://<your-verified-domain>` (HTTPS required in production).
- [ ] Set `CAREERWAVE_EMAIL_PROVIDER=smtp` and `CAREERWAVE_EMAIL_FROM=no-reply@<your-domain>`.
- [ ] Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_USE_TLS=true` in deployment secrets (never commit to Git).
- [ ] Set `CAREERWAVE_PASSWORD_RESET_ENABLED=true`.
- [ ] Verify end-to-end delivery to a real test inbox in staging before enabling in production.
