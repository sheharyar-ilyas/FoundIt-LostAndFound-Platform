# FindIt - Campus Lost and Found

Existing Flask project adapted for Render, TiDB Cloud and Brevo HTTPS email.

**Start with [DEPLOY_GUIDE.txt](DEPLOY_GUIDE.txt).** The Render blueprint is
`render.yaml`. Use a fresh TiDB database, configure secrets in Render, and
verify the student email domain. Never commit `.env`.

Original project documentation: [README_LOCAL.md](README_LOCAL.md).
Original SRS is in `docs/`. Existing features are retained; password reset
and OTP are not implemented. Cloud deployment and free-tier eligibility must
be verified in your accounts. Python syntax was checked; runtime tests require
installing dependencies (`pip install -r requirements.txt -r requirements-dev.txt`)
and running `python -m pytest -q`.
