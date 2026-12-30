# ALPHA AI VIP — online-only cloud architecture

Responses are generated only by ALPHA-native ALPHA-LM weights hosted on the
trusted inference server. There is no local rule-based, classifier, on-device
inference, or SQLite memory fallback. Conversation history and saved memories
are stored in Supabase Postgres.

Required backend variables: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (server
only), ALPHA_MODEL_CHECKPOINT (trained ALPHA-owned checkpoint path), and the
existing Supabase Auth configuration.

Apply `supabase/migrations/20261231_alpha_vip_cloud_memory.sql` before enabling
chat. Never expose the service-role key to client applications.

The model remains unavailable until a valid trained ALPHA-LM checkpoint is
deployed. The existence of model code does not prove training completion or
production quality. SQLite remains temporarily only for authentication
rate-limiting; eliminating that final server-local persistence is outstanding.
