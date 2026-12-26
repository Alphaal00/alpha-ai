# ALPHA AI 6.0 privacy notice — draft

This draft must be reviewed, completed with the operator's identity and contact
information, and published at a stable public HTTPS URL before submitting the
Android app to Google Play.

## Information processed

When you send a chat message, the app transmits its text to the ALPHA AI server
configured for this release. The server stores user and assistant messages,
and any notes you create, in its SQLite database. For model-generated replies,
the server sends the recent conversation and saved-note context to Groq's chat
completion service. Do not send passwords, payment details, or other sensitive
information.

The Android client does not include the Groq API key and does not maintain a
separate local chat-history database. The server operator controls database
access, backups, and retention. The current app has no in-app account or
message-deletion control; contact the operator below to request deletion.

## Contact and retention

- Service operator: **[add legal or business name]**
- Privacy contact: **[add monitored email address]**
- Public privacy-policy URL: **[add the final HTTPS URL]**
- Retention period: Messages and notes remain in the server database until
  deleted by the operator or after a retention schedule is established.

The operator must replace every bracketed placeholder, set a concrete retention
and deletion process, and verify the statements against the deployed service
and Groq's current terms before publication.
