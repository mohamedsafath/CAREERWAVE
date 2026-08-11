# CareerWave Data Retention & Privacy Policy

**Effective Date**: August 11, 2026

CareerWave values your privacy and is committed to transparently explaining how your data is collected, stored, processed, and deleted.

---

## 1. Information We Collect

When using CareerWave, we collect the following types of information:
- **Account Data**: Email address, bcrypt-hashed passwords, and session tokens.
- **Academic & Profile Data**: 10th and 12th grade marks, favorite subjects, technical/soft skills, interests, and achievements.
- **Assessment Data**: Quiz survey responses, dimensional fit score inputs, and recommendation feedback (+1/-1 ratings).
- **Counselor & Scout Interactions**: Chat messages, questions asked, and counselor conversation history.

---

## 2. Third-Party Data Processing (Groq API Notice)

> [!IMPORTANT]
> **Notice on AI Services**:
> Free-form text submitted to **Scout AI**, **AI Counselor**, and **Resume Enhancer** is transmitted to third-party LLM providers (including Groq API and OpenAI) for dynamic response generation.
> - Do **NOT** submit sensitive personal identifiers (Social Security numbers, passwords, financial account numbers) in chat prompts or resume text.
> - Data sent to third-party AI APIs is subject to their respective privacy terms and usage guidelines.

---

## 3. Data Retention Limits

- **Active Accounts**: Profile data and counselor history are retained as long as your account remains active.
- **Cached Snapshots**: Temporary aggregate statistics in `dashboard_snapshots` expire after 5 minutes or are overwritten periodically.
- **Audit & Security Logs**: Failed login counters and rate-limiting entries automatically expire after 15 minutes.

---

## 4. User Deletion Rights & Self-Service Account Deletion

You have the right to request complete erasure of your personal data at any time.

### How to Delete Your Data:
1. **Self-Service Deletion**: Log in to CareerWave, navigate to [`profile.html`](file:///Users/apple/Desktop/CAREERWAVE/CAREERWAVEE/CW/api/frontend/profile.html), scroll to the **Danger Zone**, and click **🗑️ Delete My Account & Data**.
2. **Cascading Erasure**: Account deletion executes an atomic cascading delete across all database tables. The following records will be permanently purged:
   - User account & credentials (`users`)
   - Personal profile details (`profiles`)
   - Counselor chat history (`counselor_history`)
   - Recommendation feedback (`recommendation_feedback`)
   - Guardrail event logs (`guardrail_events`)
   - Rate limit & OTP entries (`failed_logins`, `otp_codes`)
