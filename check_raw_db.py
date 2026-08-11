import sqlite3

db = '/Users/apple/Desktop/CAREERWAVE/CAREERWAVEE/CW/api/careerwave.db'
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

# Check the actual raw values of career_goal for the 6 suspicious users
rows = conn.execute("""
  SELECT u.id, u.email, p.full_name, p.career_goal, p.interests, p.skills, p.achievements
  FROM users u
  LEFT JOIN profiles p ON p.user_id = u.id
  WHERE u.id IN (42, 43, 45, 47, 49, 51)
""").fetchall()

print("=== RAW DB VALUES ===")
for r in rows:
    d = dict(r)
    print(f"ID={d['id']}, full_name={repr(d['full_name'])}, career_goal={repr(d['career_goal'])}")
    print(f"  interests={repr(d['interests'])}, skills={repr(d['skills'])}, achievements={repr(d['achievements'])}")
    print()

# Also check if ANY row in any column has raw HTML with angle brackets
print("=== ALL ROWS WITH HTML TAGS ===")
all_rows = conn.execute("""
  SELECT u.id, u.email, p.full_name, p.phone, p.favorite_subject, p.interests, p.skills, p.achievements, p.career_goal
  FROM users u
  LEFT JOIN profiles p ON p.user_id = u.id
""").fetchall()

found = 0
for r in all_rows:
    d = dict(r)
    for k, v in d.items():
        if v and isinstance(v, str) and '<' in v:
            print(f"RAW HTML in field '{k}' for user {d['id']} ({d['email']}): {repr(v[:200])}")
            found += 1

print(f"Total HTML-injection rows: {found}")
conn.close()
