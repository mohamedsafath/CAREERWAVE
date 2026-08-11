import sqlite3
import sys

db = '/Users/apple/Desktop/CAREERWAVE/CAREERWAVEE/CW/api/careerwave.db'
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

# Table structure
print("=== PROFILES COLS ===")
for c in conn.execute("PRAGMA table_info(profiles)").fetchall():
    print(c['name'], c['type'])

print("\n=== USERS COLS ===")
for c in conn.execute("PRAGMA table_info(users)").fetchall():
    print(c['name'], c['type'])

# Fetch all users + profiles and check every text value
print("\n=== SCANNING ALL TEXT FIELDS ===")
rows = conn.execute("""
  SELECT u.id, u.email, p.full_name, p.phone, p.career_goal, p.interests, p.skills
  FROM users u
  LEFT JOIN profiles p ON p.user_id = u.id
""").fetchall()

suspicious_patterns = ['<', 'onerror', 'javascript:', 'onload', 'alert', 'prompt', 'confirm', 'document.', 'window.']
found = []
for r in rows:
    d = dict(r)
    for k, v in d.items():
        if v and isinstance(v, str):
            lv = v.lower()
            for pat in suspicious_patterns:
                if pat.lower() in lv:
                    found.append({'field': k, 'user_id': d['id'], 'email': d['email'], 'value': v[:200]})
                    break

print(f"Found {len(found)} suspicious field values:")
for f in found:
    print(f)

conn.close()
