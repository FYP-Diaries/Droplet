import os

# Settings are read at import time; give the tests a fake project.
os.environ.setdefault("SUPABASE_URL", "https://test-project.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "anon-test-key")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "service-test-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-that-is-at-least-32-bytes-long")