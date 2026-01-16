MPesa Sandbox & ngrok testing (local development)

1) Overview
- Use Safaricom MPesa sandbox to test STK Push (Lipa na Mpesa) flows.
- Your local Django dev server must be reachable from the internet for callbacks. Use `ngrok` to expose `http://127.0.0.1:8000`.

2) Install ngrok (if not installed)
- Download from https://ngrok.com and follow platform instructions.

3) Start your Django server

```bash
# from repo root
python -m venv .venv
# activate venv (platform-specific)
# install deps
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

4) Start ngrok to forward HTTP traffic

```bash
ngrok http 8000
```

- ngrok will show a public URL like `https://abcd1234.ngrok.io` — copy that.

5) Configure MPESA sandbox
- In Safaricom sandbox dashboard, set the STK Push callback URL to:
  `https://<your-ngrok-subdomain>.ngrok.io/mpesa/callback/`
- Set the same URL in your environment variable `MPESA_CALLBACK_URL` or in `worksure/settings.py`.

6) Set environment variables for MPesa credentials (example for Linux/macOS)

```bash
export MPESA_CONSUMER_KEY=your_sandbox_consumer_key
export MPESA_CONSUMER_SECRET=your_sandbox_consumer_secret
export MPESA_SHORT_CODE=174379
export MPESA_PASSKEY=your_sandbox_passkey
export MPESA_ENV=sandbox
export MPESA_CALLBACK_URL=https://<your-ngrok-subdomain>.ngrok.io/mpesa/callback/
```

(On Windows PowerShell use `$env:MPESA_CONSUMER_KEY = '...'` etc.)

7) Initiate STK Push from the app
- Navigate to a job you created as a client and click Fund. Enter a phone number in the sandbox range (provided by Safaricom) and submit.
- The app will call Safaricom and you should get a prompt in the sandbox dashboard or via the provided test number flows.

8) Verify callback and logs
- The callback will POST to `/mpesa/callback/` on your ngrok URL.
- Check logs in `logs/mpesa.log` and `logs/worksure.log` for recorded payloads and processing results.

9) Notes
- Never commit real credentials. Use environment variables or a secrets manager in production.
- The callback handler expects `AccountReference` to contain `JOB{pk}` or a value that includes the job id. Ensure the `account_ref` you send during STK initiation matches how you want to map to jobs.
- If callbacks do not arrive, check ngrok request inspector and Safaricom sandbox logs.

10) Troubleshooting
- If you see permission/CSRF errors, ensure the callback URL is a POST and our view is `csrf_exempt`.
- If payloads are missing fields, log the complete payload and inspect `mpesa.log`.

If you want, I can:
- Add a management command to replay saved callback payloads for testing,
- Add unit/integration tests that simulate the callback payloads,
- Walk you interactively through setting up ngrok and sandbox credentials.
